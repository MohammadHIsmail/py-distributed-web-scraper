# Compliance sheet: F-Droid

## Site
- URL: https://f-droid.org/en/packages/ and the category listings (for example /en/categories/system/2/)
- Role: Site C, static HTML with 500 or more paginated pages
- Date of review: 2026-11-25 (evidence first collected), re-checked on Saturday, 2026-11-28

## robots.txt
- URL: https://f-droid.org/robots.txt
- Date fetched: 2026-11-28
- Rules that apply to our User-Agent: the file blocks about twenty AI crawlers by name (for example GPTBot, ClaudeBot, CCBot, Google-Extended). Our User-Agent is not one of them, and the `User-agent: *` rule is an empty `Disallow:`, which allows everything else. The sitemap lists 5,888 URLs (2026-11-25).
- Crawl-delay: none
- Saved copy: `fdroid-robots-2026-11-28.txt` 

## Terms
- URL(s) read: the About (https://f-droid.org/en/about/) and Docs pages (https://f-droid.org/en/docs/)
- Date read: 2026-11-28
- Relevant text: nothing about bots, scraping or crawling in About (F-Droid.org - about.pdf) or Docs (F-Droid.org - docs.pdf). 
- Conclusion: no rule against crawling found; we crawl politely at 1 request per second.

## Content access
- Public pages only; no login, no paywall, no CAPTCHA.
- Content license: each app page shows a License line, stored in the license field where it is stated on the site's lisence page "F-Droid is built on free software and only produces free software. We generally prefer the GNU licenses, but will consider other licenses in specific cases." ( GNU Affero General Public License version 3 or later (AGPLv3+) - Creative Commons Attribution-ShareAlike 3.0 License (CC-BY-SA-3.0)).
- Attribution: every stored document keeps its source URL.

## Alternative sources
- F-Droid's published repository index.
- We still crawl the pages because the assignment requires an HTML crawler with pagination for the third site.

## Chosen limits
- Rate: 1 request per second (rps: 1)
- Maximum pages: 600 (max_pages: 600)
- Maximum depth: 30 (max_depth: 30), needed to follow numbered pagination; restricted to /en/categories/ and /en/packages/

## AI note
- robots.txt blocks named AI crawlers, and pages carry the robots meta tag value DisallowAITraining.
- Instructor's written answer:  "I am checking now and i believe it should be fine"->"especially because in phase 2 we don’t actually train any models with the data (knowing that DisallowAITraining is about training models)"->"so F-Droid is fine for site. C" by Moustafa Wehbe on 2026-11-26 (see fdroid-instructor-answer.md). Reading given: Phase 2 does not train any model with the data, and DisallowAITraining concerns model training, so F-Droid is acceptable for Site C. This is the instructor's reading of the tag, not a statement by F-Droid.
- Our limits: the data is used for coursework and retrieval only, never to train or fine-tune a model, and the sample export stays small.
- If Phase 2 sends F-Droid text to a hosted language model, use a provider setting or plan that does not train on inputs, or a local model. If a Phase 2 brief adds training or fine-tuning, reopen this question first.

## Identification
- User-Agent: OnRampScraperBot/1.0 (+mailto:mhmdhismail95@gmail.com; bootcamp student project)
- Contact: mhmdhismail95@gmail.com, also included in the User-Agent string as its mailto contact.
- Sent on every request, including robots.txt.

## Contacts and incidents
An owner can reach us at the contact address above. If anyone objects, we stop crawling this site immediately and delete its data if asked.
