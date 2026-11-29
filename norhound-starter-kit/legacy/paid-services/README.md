# Quarantined paid / keyed services

These scripts are **not part of the agent** and are never run by the scored
pipeline. They are kept only as a record of what was tried.

## Why they were quarantined

On 27 Nov 2026 the organiser replied to the Signalpost entry:

> "My safety check flagged code that looked like it held API keys and sent data
> to a paid scraping service, so I couldn't run it. No one qualified this round."
>
> — Soham Sinha, *Your Signalpost entry: why it wasn't scored*

The flagged code was the October submission (commit `24fb6d6`), whose run
command wired in `GOOGLE_PLACES_KEY` and an Apify Proff.no scraper. The scored
run has been keyless since commit `d16266a`, but these files still sat in the
repository and still read those environment variables, so a static scan of any
later commit would have flagged the same pattern.

## What is here

| file | what it did | credential |
|---|---|---|
| `run_one_shot.py` | the October end-to-end runner | `GOOGLE_PLACES_KEY` |
| `run_google_places_connector.py`, `run_google_places_connector_v7.py` | Google Places ratings/reviews | `GOOGLE_PLACES_KEY` |
| `run_google_maps_reviews_connector.py` | Google Maps reviews via Apify | `APIFY_TOKEN` |
| `apify_cache.py`, `store_apify_jobs.py`, `store_apify_nav_jobs.py` | Apify dataset handling | `APIFY_TOKEN` |
| `fetch_proff_all.py`, `fetch_proff_live.py`, `run_proff_scraper.py`, `store_proff_ratings.py` | Proff.no via Apify | `APIFY_TOKEN` |
| `run_finn_jobs_connector.py` | Finn.no jobs | none, but excluded by its terms of service and it carries no organisation numbers |
| `run_instagram_connector.py` | Instagram profiles via Apify | `APIFY_TOKEN` |
| `scrape_norway_companies.py`, `run_jobs_batches.py` | Apify bulk scrapes | `APIFY_TOKEN` |
| `run_firecrawl_discovery.py` | Firecrawl Search API site discovery | `FIRECRAWL_API_KEY` |
| `run_nim_summary.py` | NVIDIA NIM LLM summaries | `NVIDIA_API_KEY` |

Every one of these files now raises `SystemExit` on import, and the environment
reads were removed, so nothing here can run even if it is called by mistake.

## What the scored run uses instead

| need | keyless replacement |
|---|---|
| ratings / reviews | Fagfolkguiden + Purehelp public directory pages |
| site discovery | `run_duckduckgo_discovery.py` (HTML, no key) |
| job postings | NAV's official feed, ATS boards, verified company-site role cards |
| summaries | `build_deterministic_summaries.py` (rule-based, no model) |

`run_external_pipeline.py` refuses `--google-places`, `--synthesize` and any
`--discovery-provider` other than `duckduckgo` with an explicit error instead of
silently falling back.

## Credentials

No `.env` file exists in this repository and none is tracked. `.gitignore`
ignores `.env`, `.env.*` and `*.env`. The scored run reads no credential of any
kind: `third_party_cost_usd` in `out/submission/official-run-report.json` is `0`.
