# Compliance sheet: crates.io

## Site
- URL: https://crates.io/crates/<name> (listing pages https://crates.io/crates?page=N&per_page=50&sort=downloads)
- Role: Site B, JavaScript-rendered (fetched with Playwright)
- Date of review: 2026-11-25 (evidence first collected), re-checked on Saturday, 2026-11-28

## robots.txt
- URL: https://crates.io/robots.txt
- Date fetched: 2026-11-28
- Rules that apply to our User-Agent: `User-agent: *` with an empty `Disallow:`, which allows everything.
- Crawl-delay: none
- Saved copy: `crates-robots-2026-11-28.txt`

## Terms
- URL(s) read: crates.io usage policy (https://crates.io/policies) and the Data Access Policy (https://crates.io/data-access)
- Date read: 2026-11-26
- Usage policy: it contains no crawling ban. The relevant text rules out using the servers for "using our servers for any form of excessive automated bulk activity, to place undue burden on our servers through automated means, or to relay any form of unsolicited advertising or solicitation through our servers, such as get-rich-quick schemes".
- Data Access Policy: asks automated clients to stay at 1 request per second or less "A maximum of 1 request per second" and to identify themselves; requests without a User-Agent are refused "A user-agent header that identifies your application. We strongly suggest providing a way for us to contact you (whether through a repository, or an e-mail address, or whatever is appropriate) so that we can reach out to work with you should there be issues". 
- Saved copy: crates.io_ data access policy.pdf, crates.io_ usage policies.pdf
- Conclusion: crawling at under 1 request per second with an identifying User-Agent is within both policies.

## Content access
- Public pages only; no login, no paywall, no CAPTCHA.
- Content license: crates.io's usage policy (read 2026-11-28) states no license for the crate data it serves. Each crate's own license is shown on its page as an SPDX expression and stored in the license field of the document. We store only the metadata the assignment needs and keep the source URL with every document as attribution.
- Other licenses checked: the crates.io source code (https://github.com/rust-lang/crates.io) is licensed MIT OR Apache-2.0, and the usage policy text is licensed CC BY 4.0. Neither covers the crate data.
- Attribution: every stored document keeps its source URL.

## Alternative sources
- crates.io API, the sparse index and the database dump.
- We still crawl the pages because the assignment requires a browser-based crawler for a JavaScript site. The raw HTML does not contain the crate description, so the pages must be rendered.

## How the browser limits load
A crate page makes 4 or 5 background API calls. Our browser blocks images, media, fonts and every API call except /api/v1/crates/<name>?include=keywords,categories,downloads,default_version, which carries the name, description, license, version, keywords and categories. That leaves one API call per page load.

## Chosen limits
- Rate: 0.4 pages per second (rps: 0.4), so the site sees well under 1 request per second
- Maximum pages: 160 (3 listing pages of 50 crates plus crate pages)
- Maximum depth: 1 (max_depth: 1), restricted to /crates URLs

## Identification
- User-Agent: OnRampScraperBot/1.0 (+mailto:mhmdhismail95@gmail.com; bootcamp student project)
- Contact: mhmdhismail95@gmail.com, also included in the User-Agent string as its mailto contact.
- Sent on every request: robots.txt is fetched with the crawler's HTTP client, which sets this User-Agent. Pages are loaded in a Playwright browser context created with the same User-Agent, so it is also sent on the page's own background API request. Confirmed on 2026-11-28 with a local test that recorded the header seen by a test server on both the page and a background API request (docs/evidence/crates-user-agent-check.txt).

## Contacts and incidents
An owner can reach us at the contact address above. If anyone objects, we stop crawling this site immediately and delete its data if asked.
