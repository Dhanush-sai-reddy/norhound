# Dead Ends — Sources Tested and Why They Cannot Be Used

Every source below was tested live on 5–6 Oct 2026 from the working environment
(Norway-routed and plain HTTP). Each entry records the exact failure mode so no
one wastes time re-trying them. "Dead" here means: **not usable for the
evaluator's live one-command run, and/or not legally/practically matchable to
an exact organisasjonsnummer.**

## Hard-blocked by bot protection (Cloudflare / WAF) — confirmed 403 or challenge

| Source | Test | Result | Why it matters |
|---|---|---|---|
| **Trustpilot** `trustpilot.com/review/<domain>` | plain urllib → **403** (all 10/10 companies); Playwright Chromium → **Cloudflare "Verifying Connection"** interstitial | Blocked at layer 7 for both plain HTTP and headless browser. Needs residential proxy farm. Also: Trustpilot ToS disallows scraping; reviewer explicitly disallows unofficial clients as sole evidence. |
| **Proff.no** search + profile | plain urllib → **403**; Playwright Chromium → **403 "request could not be satisfied"** | Cloudflare block. A paid scraping service was the only route that worked, and it is removed: this entry is keyless, so proff.no rows are excluded by host. |
| **Gulesider.no** | plain urllib → **403**; a paid scraping service ran 7+ min and returned **0 items with org numbers** (it does not fetch `organizationNumber` even with fetchDetails) | CloudFront + the output lacks org numbers → **no exact-entity matching possible**. Dead on both axes. |
| **Purehelp.no** | plain urllib → **200 but body is the Cloudflare "Just a moment…" challenge page** (5.5KB JS shell; zero data; no org number in DOM) | Fake 200. SPA behind Cloudflare — data never loads without solving the challenge. |
| **1881.no** | search + profile URL guesses → **404 on every tested pattern** | No working URL pattern found that exposes company data; presumed SPA/blocked. |

## Reachable but structurally useless for this task

| Source | Test | Result |
|---|---|---|
| **Finn.no jobs** | A paid scraping service returned 223 job postings for 50 companies, **zero org numbers in output** (employer names only); Finn.no's terms also forbid this use | Name-only matching ≠ exact entity, and the route needs a credential. Removed; Finn.no is excluded. |
| **Instagram** | A paid scraping service returned **206 errors and 1 observation** across 497 candidate links | Rate limits and organisational restrictions. Instagram scraping also violates platform ToS → unusable as sole published evidence anyway. Removed. |
| **Google Maps via a paid scraping service** | Worked (600 obs / 31 companies) BUT **only ~30 reviews per 50-company batch regardless of maxItems** | Capped results, and the route needs a credential. Removed; google.com is excluded by host. |
| **NewsAPI.org key** | Acquired but **free tier = 2,000 req/day, no Norwegian local coverage** | Small local firms are not in international news indices. RSS feeds of NRK/E24/Dagbladet/Nettavisen are free and equivalent → no key needed. |
| **NAV pam-stilling-feed legacy endpoint** | `pam-api.nav.no/public-feed/v2/events` → **404** | Wrong path; working search API is `arbeidsplassen.nav.no/stillinger/api/search` (200 ✅). Already covered by `run_nav_job_feed_connector.py`. |

## Working sources (kept, in pipeline)

| Source | Status | Notes |
|---|---|---|
| BRREG Enhetsregisteret / Regnskapsregisteret / virksomhet.brreg.no | ✅ 200 | Core identity + financials + workforce snapshot |
| Company websites (deep crawl, 24 priority links) | ✅ | Social handles, jobs, news, descriptions |
| Fagfolkguiden `/bedrift/<orgnr>` | ✅ direct HTTP 200 | Embedded Google aggregate rating + sentiment |
| NAV arbeidsplassen search API | ✅ 200 | Jobs with org-number resolution via feed index |
| Wikidata SPARQL | ✅ | Profiles/handles for larger companies |
| E24 / NRK / Dagbladet / Nettavisen RSS | ✅ 200 | Dated activity/news with retained body text |

## Rule distilled

A source is usable for published claims only if **all three** hold:

1. **Reachable** without solving a bot challenge from a clean IP (200 with real content, not a challenge shell).
2. **Matchable** to the exact organisasjonsnummer — via org number on page/API, or exact website-domain equality.
3. **Rights-clean** — permitted public page or official API; platform-restricted scrapes (LinkedIn/Instagram/Meta/Glassdoor/Indeed) may not be sole evidence.

Everything in the top two tables fails at least one rule.
