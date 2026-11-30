# External connectors — the current keyless inventory

> **This entry is keyless end to end: no API key, no login, no paid account, no
> credential tied to our own account on any other service. The declared external
> cost per official batch is $0.** See [`../../KEYLESS.md`](../../KEYLESS.md)
> for the rule, the two greps that prove it and the measured clean-machine run.

Every connector below is a **public page** or an **official open registry**. A
source that needs a credential is out — not behind a flag, not in a `legacy/`
folder, not as a "recommended production path" in a document. The paid and
keyed connectors were **deleted** on 29 Nov 2026 (20 Python scripts and 2 shell
drivers); nothing in the pipeline reads a credential, and every stored page body
goes through `norway_company_agent.redaction` before it is written.

Individual connectors remain quarantined until their data-rights and held-out
gates pass; planned or experimental output earns zero.

## What is in the default run

| Connector | Source class | What it yields | Keyless how |
|---|---|---|---|
| `run_competition_batch.py` (Brønnøysund Enhetsregisteret) | official open registry (NLOD 2.0) | identity, financials, roles, group links, workplaces | bulk dump + public entity API |
| `run_registry_updates_connector.py` | official open registry | dated registry changes | public announcements feed |
| `run_scrapy_websites.py` + `extract_registry_proved_site_observations.py` | public page (the company's own site) | description, social handles, dated news, careers pages | robots.txt honoured, bounded pages, content hashed |
| `extract_company_site_news.py` | public page | dated company activity | sitemap- and path-driven, re-verified against frozen evidence |
| `extract_jobs_from_sitemap.py` | public page | role cards from the company's own sitemap | the link must be in the company's own exact-identity site |
| `run_ats_jobs_connector.py` | public page (public ATS board) | role cards | reached only through a link on the company's own site; the link page is frozen evidence |
| `run_nav_job_feed_connector.py` | official public API | job postings | the advertiser's exact organisation number is on the posting |
| `run_wikidata_connector.py` | open registry (CC0) | company profile, social handles | public SPARQL endpoint, no key |
| `run_gleif_connector.py` | public LEI registry | legal-entity identity proof | `validatedAs` carries the organisation number |
| `run_fagfolkguiden_reviews_connector.py` | public directory page | aggregate rating, profile metrics | only where the page carries the exact organisation number; aggregate only, never review text |
| `run_duckduckgo_discovery.py` | public HTML search page | **candidate** company sites | transient: search output is discarded, only independently fetched, exact-identity page evidence is retained |

Search results are **candidates only, never claim evidence**: a fact is
published only when the page itself proves the exact legal entity.

## Missing-website discovery

Use the [Brønnøysund entity registry](https://data.brreg.no/enhetsregisteret/api/dokumentasjon/en/index.html)
first. Its open data is available under [NLOD 2.0](https://data.norge.no/nlod/en/2.0). Search is only
for an entity whose registry website is absent, invalid, or dead.

The one discovery path in the tree is `run_duckduckgo_discovery.py`: a free,
API-key-free HTML search endpoint whose output is transient. It keeps the search
output in memory, immediately crawls an accepted candidate, and discards raw
titles, snippets, ranks, query text and response bodies. It rejects directories
and social networks, and publication still requires independently fetched proof
of the exact legal entity.

There is **no contracted search-API connector** and none may be added: every
commercial search API needs a credential on our account, which is out by the
keyless rule.

Do not use Google or Bing grounding output to build a stored crawl corpus. Google Custom Search JSON API
is [closed to new customers and scheduled to discontinue on 1 January 2027](https://developers.google.com/custom-search/v1/overview).
Any other commercial search or scraping service is out for the same reason.

Production discovery gate:

- at least 500 frozen organisations, including at least 200 verified site-exists positives, 150 hard
  parent/franchise/ambiguous negatives, and 100 no-site or unresolved cases;
- at least 300 published predictions;
- exact-domain precision at least 99.5%, recall at least 70%, and eligible-population coverage at least 35%;
- zero wrong-company publications; and
- URL, redirect chain, retrieval time, content hash, exact-entity proof, cost, and latency for every publication.

## Norwegian company sentiment

Sentiment is **derived deterministically from the rating** that the
Fagfolkguiden connector already publishes (rating ≥ 4.0 → `positive`, 3.0–3.9 →
`neutral`, < 3.0 → `negative`). No model, no key, no inference service.

`run_sentiment_model.py` is a local, open-weights experiment (Apache-2.0 /
CC BY 4.0 models, downloaded once, run offline). It is **not** part of the
default run, and its checked-in three-snippet output is a synthetic runtime smoke
test, not evaluation evidence. It may only ever run locally on downloaded open
weights; a hosted model API needs a credential and is out.

The research references below are useful for a future local model, not for a
hosted one:

- [`NOSIBLE/financial-sentiment-v1.2-base`](https://huggingface.co/NOSIBLE/financial-sentiment-v1.2-base) (Apache-2.0)
- [`ltg/norbert3-base_sentence-sentiment`](https://huggingface.co/ltg/norbert3-base_sentence-sentiment) (CC BY 4.0)
- [NoReC](https://github.com/ltgoslo/norec) and
  [`ltg/norec_sentence`](https://huggingface.co/datasets/ltg/norec_sentence) — the text is CC BY-NC 4.0, so it is not a commercial corpus.

POC sentiment gate:

- at least 300 recent exact-company snippets, independently labelled and adjudicated, with positive,
  neutral, and negative support; include mixed items when the product intends to publish that class;
- exact-entity errors: zero;
- evidence support: 100%, including source URL, retrieval time, content hash, and claim span;
- positive and negative precision at least 90%, macro-F1 at least 0.80, and coverage at least 50%; and
- company-owned marketing copy always rejected as independent sentiment.

For production claims, use at least 600 entity-event bundles with national/local, Bokmål/Nynorsk, sector,
name-collision, negation, allegation, and stale-item stress cases. A company-level rollup requires at least
two independent publishers; otherwise expose only dated item-level context or abstain.

## Excluded on purpose

| Source | Why it is excluded |
|---|---|
| Google Maps / Places | the terms prohibit the use, and the API needs a credential |
| Any paid scraping service | it needs a credential tied to our own account, so the run cannot be reproduced |
| Finn.no | no organisation numbers on the site, and the terms forbid the use |
| proff.no | the permission state cannot be re-verified (HTTP 403) |
| Trustpilot | robots.txt disallows all crawling |
| LinkedIn, Meta, Indeed, Glassdoor | access restrictions apply; they appear only as identity cross-links published by the company itself |

The probe results behind these exclusions are in
[`evidence/keyless-review-sources.md`](evidence/keyless-review-sources.md) and
[`RECALL_LEVERS.md`](../RECALL_LEVERS.md).
