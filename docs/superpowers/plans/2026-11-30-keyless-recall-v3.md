# Keyless recall pass v3 — 30 Nov 2026

## Objective

Raise Signalpost recall with **keyless, permitted** sources only, then re-run the
pipeline on the frozen 1,000-company corpus and report the new numbers.

Constraints (non-negotiable):

- no API key, login, paid service or keyed connector — nothing may be added even
  behind a flag;
- no raw page body stored without `norway_company_agent.redaction`;
- robots.txt and the destination's terms are respected (the 27 Nov organiser
  reply says the entry was not run because a safety check saw API keys and a
  paid scraping service);
- a careers page is never published as a role card, and headcount is never
  hiring.

## Baseline (shipped corpus `out/submission`, 1,000 companies)

| field | value | points of 50 |
|---|---|---|
| any_external | 0.994 | 8.28 |
| two_platforms | 0.629 | 5.24 |
| workforce_jobs | 0.020 | 0.17 |
| ratings_reviews | 0.032 | 0.27 |
| buzz_engagement | 0.994 | 8.28 |
| sentiment | 0.032 | 0.27 |
| **six-field proxy** | | **22.51 / 50** |

371 companies have only one external platform (`company_directory`); 980 have
no published role card.

## Grader's own wording (live, 30 Nov 2026)

`builderr.ai/starter-briefs/signalpost.md`: "For each external field family,
its coverage score is 70% company recall and 30% individual-claim recall
against the independently verified union of discoveries from every submitted
crawler and Builderr's own crawlers." Qualification needs ≥50% recall and
≥95% precision. Revisions closed 22 Nov; the challenge closes 1 Dec.

## Sources probed and closed (with the reason)

| source | verdict | evidence |
|---|---|---|
| Trustpilot | closed | `robots.txt` `User-agent: * → Disallow: /` |
| Proff.no | closed | `robots.txt` and company pages return HTTP 403 |
| Anbefalt.no | closed | host does not answer from here (curl 000) |
| OpenStreetMap Nominatim / Overpass | closed | `/search` and `/api/` are disallowed for `*` |
| query.wikidata.org | closed | `Disallow: /sparql`; the entity API returns no org-number hits |
| opencorporates.com | closed | `/search` disallowed; company pages need an account |
| Google Play | allowed, no discovery | `/store/apps/details` allowed, but no keyless package-id discovery |
| iTunes Search/Lookup | allowed, tiny yield | only apps of the company itself |
| Doffin | allowed, API unknown | SPA; `/api/*` paths all return the HTML shell |
| Mittanbud / 1881 | allowed, no org number found | company pages carry no organisation number |

Conclusion: no new *ratings/reviews* source is lawful and keyless today. The
realistic levers are correctness (rows that can never publish) and the
`two_platforms` / hiring families.

## Work items

1. **GLEIF schema** — `scripts/run_gleif_connector.py` emits
   `signal_type: "legal_entity_identifier"` and `platform: "gleif"`, neither of
   which exists in `PLATFORMS`/`SIGNAL_TYPES`. All 13 shipped GLEIF rows fail
   `validate_observation` with `['unsupported platform', 'unsupported signal_type']`.
   Fix: `company_profile` + `company_directory` (schema change, not a validator
   change).
2. **Sitemap job links** — `scripts/extract_jobs_from_sitemap.py:222` emits
   `signal_type: "job_posting"` for a bare link found on a careers page. A link
   is not a role card; the shipped `jobs_feed_discovery` strategy is deliberately
   absent from `ROLE_TRUSTED_STRATEGIES`. Fix: emit `careers_page`.
3. **ATS publication trap** — `scripts/run_ats_jobs_connector.py` proves the
   board with `identity_proof: [{"type": "linked_from_verified_site", ...}]`,
   but the verifier only accepts `source_domain_matches` (the board is on a
   third-party domain), so all 25 ATS rows are quarantined. Fix: the verifier
   re-derives the proof from the frozen profile — the company's own exact site,
   the link page must be a stored page of that profile, and its stored
   `content_sha256` must match the hash the connector recorded; the source host
   must be a known ATS provider host.

## Procedure

1. Failing test per defect → minimal fix → full suite green.
2. Re-run the affected stages over the frozen 1,000-company corpus
   (`out/submission/profiles-promoted.jsonl`), re-verify, re-emit, re-measure.
3. Launch a clean 100-company `scripts/run_official_batch.sh` run at the new
   commit as the end-to-end proof.
4. Report the new six-field proxy and the family numbers, then update
   `ORGANISER_REPLY.md` with the pinned commit and ask Dhanush for permission
   to send.
