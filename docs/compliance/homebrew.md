# Compliance sheet: Homebrew formulae

## Site
- URL: https://formulae.brew.sh/formula/
- Role: Site A, static HTML (fetched with plain HTTP)
- Date of review: 2026-11-25 (evidence first collected), re-checked on Saturday, 2026-11-28

## robots.txt
- URL: https://formulae.brew.sh/robots.txt
- Date fetched: 2026-11-28
- Rules that apply to our User-Agent: none. The file contains only a `Sitemap:` line (the sitemap lists 16,642 URLs on 2026-11-25), so it restricts nothing.
- Crawl-delay: none
- Saved copy: `homebrew-robots-2026-11-28.txt`

## Terms
- URL(s) read: https://docs.brew.sh/, https://docs.brew.sh/Homebrew-Package-Policies, https://docs.brew.sh/Homebrew-Security-and-Supply-Chain, https://docs.brew.sh/Homebrew-Governance
- Date read: 2026-11-28
- Relevant sentence: no rule against crawling or reading the website was found. What exists in the Homebrew repository is a build-time performance table and an AI policy for contributors who submit issues or pull requests; neither is a rule about reading the website.
- Conclusion: silence is not permission, so we crawl politely (1 request per second, about 300 pages) and note that Homebrew also publishes a JSON API, the lighter route for bulk data.

## Content access
- Public pages only; no login, no paywall, no CAPTCHA.
- Content license: BSD 2-Clause "Simplified" License
- Attribution: every stored document keeps its source URL, and the export carries it.

## Alternative sources
- Homebrew's JSON API.
- We still crawl the pages because the assignment requires an HTML crawler; the static formula pages also give HTML tables (the "Depends on" table) to extract.

## Chosen limits
- Rate: 1 request per second (rps: 1)
- Maximum pages: 300 (max_pages: 300)
- Maximum depth: 1 (max_depth: 1), restricted to /formula/ URLs

## Identification
- User-Agent: OnRampScraperBot/1.0 (+mailto:mhmdhismail95@gmail.com; bootcamp student project)
- Contact: mhmdhismail95@gmail.com, also included in the User-Agent string as its mailto contact.
- Sent on every request, including robots.txt.

## Contacts and incidents
An owner can reach us at the contact address above. If anyone objects, we stop crawling this site immediately and delete its data if asked.
