import asyncio
import hashlib
import os
import time
from collections import deque

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse

app = FastAPI()
N_ITEMS = int(os.getenv('N_ITEMS', '600'))
PER_PAGE = 25
N_LIST_PAGES = (N_ITEMS + PER_PAGE - 1) // PER_PAGE
LATENCY_MS = int(os.getenv('LATENCY_MS', '0'))
Q = chr(34)
edits: dict[int, str] = {}
deleted: set[int] = set()
counters: dict[str, int] = {}
hits: deque[float] = deque(maxlen=200000)


@app.middleware('http')
async def record(request: Request, call_next):
    if not request.url.path.startswith('/admin'):
        hits.append(time.monotonic())
        if LATENCY_MS:
            await asyncio.sleep(LATENCY_MS / 1000)
    return await call_next(request)


def page(title: str, body: str) -> str:
    return f"""<!doctype html><html><head><title>{title} | Test</title><script>var x = 1;</script></head><body>
<nav><a href='/'>Home</a></nav><div class='ads'>Advertisement</div>
<main><h1>{title}</h1>{body}</main><footer>Test footer</footer></body></html>"""


def counted(name: str) -> int:
    counters[name] = counters.get(name, 0) + 1
    return counters[name]


@app.get('/robots.txt', response_class=PlainTextResponse)
def robots() -> str:
    return 'User-agent: *\nDisallow: /private/\nDisallow: /admin/\n'


@app.get('/', response_class=HTMLResponse)
def home() -> str:
    lists = ''.join(
        f'<li><a href=/items?page={n}>Items page {n}</a></li>' for n in range(1, N_LIST_PAGES + 1)
    )
    extras = (
        '<li><a href=/private/secret>Private</a></li><li><a href=/hang>Hang</a></li>'
        '<li><a href=/always-fail>Always fails</a></li><li><a href=/js/1>JavaScript pages</a></li>'
        + ''.join(f'<li><a href=/throttle/{n}>Throttled {n}</a></li>' for n in range(1, 11))
        + ''.join(f'<li><a href=/flaky/{n}>Flaky {n}</a></li>' for n in range(1, 4))
    )
    return page('Test site', f'<ul>{lists}{extras}</ul>')


@app.get('/items', response_class=HTMLResponse)
def items(page_no: int = Query(1, alias='page')) -> str:
    ids = [
        i
        for i in range((page_no - 1) * PER_PAGE + 1, min(page_no * PER_PAGE, N_ITEMS) + 1)
        if i not in deleted
    ]
    links = ''.join(f'<li><a href=/items/{i}>Item {i}</a></li>' for i in ids)
    return page(f'Items page {page_no}', f'<ul>{links}</ul>')


@app.get('/items/{item_id}')
def item(item_id: int, request: Request):
    if item_id in deleted or not 1 <= item_id <= N_ITEMS:
        return Response('not found', status_code=404)
    text = edits.get(item_id, f'Original description of item {item_id}.')
    html = page(
        f'Item {item_id}',
        f'<p>{text}</p><ul><li>Category {item_id % 7}</li></ul>'
        f'<table><tr><th>Field</th><th>Value</th></tr><tr><td>price</td><td class=price>{item_id % 90 + 10}</td></tr></table>',
    )
    etag = Q + hashlib.md5(html.encode()).hexdigest() + Q
    if request.headers.get('if-none-match') == etag:
        return Response(status_code=304, headers={'ETag': etag})
    return HTMLResponse(html, headers={'ETag': etag})


@app.get('/js/{n}', response_class=HTMLResponse)
def js_page(n: int) -> str:
    nxt = f'<a href=/js/{n + 1}>Next</a>' if n < 20 else ''
    return (
        f'<!doctype html><html><body><div id=app></div><script>setTimeout(function () {{'
        f"document.getElementById('app').innerHTML = '<article><h1>JS page {n}</h1>"
        f"<p>Rendered by script.</p>{nxt}</article>'; }}, 300);</script></body></html>"
    )


@app.get('/hang')
async def hang() -> Response:
    await asyncio.sleep(120)
    return Response('late')


@app.get('/always-fail')
def always_fail() -> Response:
    return Response('unavailable', status_code=503)


@app.get('/throttle/{n}')
def throttle(n: int) -> Response:
    if counted('throttle') % 3 == 0:
        return Response('slow down', status_code=429, headers={'Retry-After': '3'})
    return HTMLResponse(page(f'Throttled {n}', '<p>Served after backoff.</p>'))


@app.get('/flaky/{n}')
def flaky(n: int) -> Response:
    if counted(f'flaky{n}') <= 2:
        return Response('try later', status_code=503)
    return HTMLResponse(page(f'Flaky {n}', '<p>Succeeded on the third attempt.</p>'))


@app.get('/private/secret', response_class=HTMLResponse)
def private() -> str:
    return page('Private', '<p>Crawlers must never request this.</p>')


@app.post('/admin/edit/{item_id}')
def admin_edit(item_id: int, text: str) -> dict:
    edits[item_id] = text
    return {'ok': True}


@app.post('/admin/delete/{item_id}')
def admin_delete(item_id: int) -> dict:
    deleted.add(item_id)
    return {'ok': True}


@app.post('/admin/reset')
def admin_reset() -> dict:
    for store in (edits, deleted, counters, hits):
        store.clear()
    return {'ok': True}


@app.get('/admin/stats')
def admin_stats() -> dict:
    times, best, lo = list(hits), 0, 0
    for hi, t in enumerate(times):
        while t - times[lo] > 1.0:
            lo += 1
        best = max(best, hi - lo + 1)
    return {'total_requests': len(times), 'max_requests_in_any_second': best}
