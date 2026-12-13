import re
from collections import Counter

from scraper.rag import prompts
from scraper.rag.citations import AnswerFormatError, parse_answer

BATCH_CHARS = 16000  # reports per map call (about 4000 tokens)
MAX_BATCHES = 5  # at most this many map calls per question
KEEP_POINTS = 8  # points that reach the final prompt
LISTING_IN = 4  # a page that more than this many reports list is a listing page, not evidence

# Words of a broad question: it asks about the whole corpus, not about one named package. The handbook lets a
# model route the question; a word list costs no call, and a wrong guess only moves the question to the
# other path, where the chunks and the facts are still sent. A word inside a name does not count: the
# package `adwaita-icon-theme` is not a question about themes.
BROAD = re.compile(
    r'(?<![\w-])(overall|in general|generally|main (kinds|types|themes|categories|groups)|'
    r'(kinds|types|sorts|groups) of|themes?|most common|common (themes|kinds|types)|overview|'
    r'across (all|the|these)|summar\w+|what (do|are) (the )?(crates|formulae|apps|packages) (mostly|typically)|'
    r'broadly|big picture)(?![\w-])',
    re.I,
)


def is_broad(question: str) -> bool:
    return bool(BROAD.search(question))


def format_report(report: dict) -> str:
    findings = '\n'.join(f'  - {f}' for f in report['findings'])
    return (
        f'Report {report["id"]}: {report["title"]} ({report["size"]} nodes)\n'
        f'{report["summary"]}\n{findings}'
    )


# Split the reports into batches that each fit in one prompt, at most MAX_BATCHES of them (the biggest
# communities come first, so the ones left out are the smallest).
def batches(reports: list[dict]) -> list[list[dict]]:
    out: list[list[dict]] = []
    size = 0
    for report in reports:
        text = format_report(report)
        if not out or size + len(text) > BATCH_CHARS:
            if len(out) == MAX_BATCHES:
                break
            out.append([])
            size = 0
        out[-1].append(report)
        size += len(text)
    return out


# The points of one map reply, with a score from 0 to 100 each. A point of a report that was not in the
# batch, with no text, or with a score of 0 is dropped. A reply that is not JSON gives no points.
def parse_points(text: str, allowed: set[int]) -> list[dict]:
    try:
        raw = parse_answer(text)
    except AnswerFormatError:
        return []
    points = []
    for item in raw.get('points') if isinstance(raw.get('points'), list) else []:
        if not isinstance(item, dict):
            continue
        try:
            report, score = int(item.get('report')), float(item.get('score'))
        except (TypeError, ValueError):
            continue
        body = str(item.get('text') or '').strip()
        if report in allowed and body and score > 0:
            points.append({'report': report, 'text': body[:400], 'score': min(score, 100.0)})
    return points


# Reduce: the best points of all batches, best first.
def reduce_points(points: list[dict], keep: int = KEEP_POINTS) -> list[dict]:
    return sorted(points, key=lambda p: (-p['score'], p['report']))[:keep]


LOAD = """
SELECT id, size, title, summary, findings, urls FROM kg_community
WHERE summary IS NOT NULL ORDER BY size DESC, id
"""


def load_reports(conn) -> list[dict]:
    return [dict(r) for r in conn.execute(LOAD).fetchall()]


# The page to cite for a report: the first one that is not a listing page (the F-Droid package list is the
# first page of many reports and shows nothing about the claim). If all of its pages are listings, the first.
def cite_url(urls: list[str], listed: Counter) -> str:
    return next((u for u in urls if listed[u] <= LISTING_IN), urls[0])


# Session 18, global search: ask each batch of community reports what helps with the question (map), keep the
# best points (reduce). Each point becomes one numbered source for the answer step; its URLs are the pages of
# the packages in that community, so a claim built on it can still be traced to pages. No database is used
# here, so no connection is held while the model works. Returns the sources and the tokens of each model call
# as (input, output, cached), for the cost ledger. No sources when no report helps.
def global_sources(
    reports: list[dict], question: str, chat
) -> tuple[list[dict], list[tuple[int, int, int]]]:
    by_id = {r['id']: r for r in reports}
    points: list[dict] = []
    used: list[tuple[int, int, int]] = []
    for batch in batches(reports):
        user = (
            prompts.load('global_map_user')
            .replace('{question}', question)
            .replace('{reports}', '\n\n'.join(format_report(r) for r in batch))
        )
        done = chat.complete(
            prompts.load('global_map_system'), user, json_mode=True, temperature=0.0, max_tokens=700
        )
        used.append((done.input_tokens, done.output_tokens, done.cached_tokens))
        points += parse_points(done.text, {r['id'] for r in batch})
    listed = Counter(url for r in reports for url in set(r['urls']))
    sources = []
    for point in reduce_points(points):
        report = by_id[point['report']]
        if not report['urls']:
            continue  # a point with no page behind it cannot be cited
        sources.append(
            {
                'id': f'community:{report["id"]}',
                'kind': 'report',
                'community_id': report['id'],
                'title': report['title'],
                'url': cite_url(report['urls'], listed),
                'urls': report['urls'],
                'text': f'{report["title"]} ({report["size"]} nodes): {point["text"]}',
            }
        )
    return sources, used


# What the API and the UI see of a report point. The number matches the citation number in the answer.
def report_view(number: int, source: dict) -> dict:
    return {
        'number': number,
        'kind': 'report',
        'community_id': source['community_id'],
        'title': source['title'],
        'url': source['url'],
        'urls': source['urls'],
        'text': source['text'],
    }
