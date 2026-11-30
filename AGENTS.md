# AGENTS.md — Signalpost Hackathon Agent Context

This file provides complete context for any agent working on the NorHound Signalpost submission. Read this before making any changes.

---

## 🎯 Challenge Overview

**Signalpost: Build An Agent That Finds Company Information** (Builderr / Unstop)
- **Deadline (current Builderr brief, retrieved 17 Nov 2026):** entries and
  revisions accepted **through 22 November 2026**. Up to **four revised exact
  commit hashes** through that date (five versions in total). The October
  dates still shown on the Unstop listing (share 17 Oct, revisions 18 Oct,
  run through 21 Oct) are **superseded** — Builderr's platform rules say the
  challenge page wins when a summary conflicts with it.
  Evidence: `norhound-starter-kit/docs/evidence/signalpost-requirements-2026-11-17.md`
- **Prize Pool:** $2,500 ($2,000 main + $500 JBOX bonus + $400 community awards)
- **Submit to:** submit@builderr.ai

### The Task
Build an agent that, given a Norwegian company number (organisasjonsnummer), searches **permitted public sources** and returns a company profile with facts, source links, and dates.

**Current official batch:** 1,000 companies now, possibly 1,100 — Builderr
supplies the companies for every official run. The submission unit is the
**agent plus a 100-company smoke-test result**; precomputed profiles and a
company manifest are **not** submitted or scored. Local testing at 1,000+
companies is encouraged.

**Key constraint:** Every fact must be correctly matched to its company — a material wrong-company match fails the entry.

---

## 📊 Scoring Breakdown (100 pts)

> **⚠️ SUPERSEDED 1 Oct 2026** — the rubric changed to
> **Recall 50 / Evidence 30 / Synthesis 12 / UX 8**. See
> "🔄 CURRENT RUBRIC — Re-evaluation" below. Kept for the original review only.

| Category | Points | What It Measures |
|----------|--------|-----------------|
| **Coverage** | 35 | How much information found (70% company coverage + 30% claim count, per field type) |
| **Correctness** | 30 | Facts match the right company, with valid source + date |
| **Update correctness** | 20 | Refresh shows real changes, preserves history, no duplicates |
| **Useful summary** | 10 | Profile explains what company does, changes, unknowns |
| **Usability** | 5 | User can find, compare, verify on desktop and mobile |

### Qualification Gates (SUPERSEDED — see the current gates below)
- ≥ **65/100 overall**
- ≥ **21/35 coverage** ← no longer a gate
- ≥ **60% weighted external company recall** (across ≥3 field types with ≥15 opportunities) ← no longer a gate
- ≥ **95% external precision** (exact entity match)
- **No fabricated financial values**
- **No material wrong-company publication**
- Return exactly 100 terminal envelopes per daily batch ← now one envelope per company in the supplied official batch
- Idempotent refresh (same input → same output + preserved history)

### Daily Run Limits (SUPERSEDED — see the current budget below)
- **45 minutes**
- **2,000 outbound requests**
- **$10 external API costs** per batch of 100 companies

---

## ✅ CURRENT REQUIREMENTS (Builderr brief + evaluation contract, retrieved 17 Nov 2026)

**Qualification gates (current):**
- ≥ **65/100 overall**
- ≥ **95% precision** — at least 95 of every 100 checked published claims correct and attributed to the right company
- **No separate recall/coverage threshold** — "coverage and recall contribute to the score; they are not separate qualification thresholds"
- **No fabricated financial values**, **no material wrong-company publication**
- **Exactly one terminal envelope per company in every official batch**
- Explicit availability states (`available`, `not_available`, `blocked`,
  `not_applicable`, `ambiguous`, `failed`), never zero for absence
- **Idempotent refresh with prior snapshots preserved**
- Claim-level source URL, retrieval time and reporting period; reproducible
  setup, pinned dependencies and one evaluator command

**Run budget (current):** Builderr supplies "a fixed time and resource budget
for each official run"; no numeric limit is published on the current pages.
The old 45 min / 2,000 requests / $10 figures belong to the superseded
100-company Unstop listing. Our measured cost is **$0 external**. The v2 corpus
(`v2-20261119T195306Z`) used **23,096 requests** and ~**187 min active work**;
the wall-clock figure includes a ~10 h infrastructure restart (recorded as
`runtime_ms_wall_clock` in `official-run-report.json`). The 17–18 Nov rehearsal
measured 119.2 min / 22,166 requests at 11.9 min per 100 companies.

**Submission email (current):** repository URL, exact commit hash,
100-company smoke-test result or report, one run command, models/APIs/licences,
expected cost per official batch, agent name and contact → `submit@builderr.ai`.

**Status: v2 sent 20 Nov 2026 (`a99b4a4`).** The v1 revision (`d16266a`) was sent
19 Nov and is superseded. The v2 corpus commit `a99b4a4` (code + corpus) is on
`main`; docs-only commits after it pin the hash in `SUBMISSION_EMAIL.md` and
record the send. The v2 email body (16,910 chars, subject "Signalpost revision
— NorHound Company Research Agent (commit a99b4a4)") was sent to
`submit@builderr.ai` and read back from Gmail's Sent folder (subject and hash
verified). v2 adds role cards, sitemap-driven news depth,
register-sole-declarer sites and GLEIF identity: 113,439 claims, 43,756
evidence records, six-field proxy 22.5083, family analogue 49.60, precision
1.0, 0 wrong-company publications. Do not re-send; another revision needs a
new commit hash and a new email.

---

## 🚨 ORGANISER REPLY (27 Nov 2026) — the entry was not scored

Soham Sinha, *"Your Signalpost entry: why it wasn't scored"*, 27 Nov 2026 22:26:

> "My safety check flagged code that looked like it held API keys and sent data
> to a paid scraping service, so I couldn't run it. **No one qualified this
> round.**"

The thread quotes the **October** submission (commit `24fb6d6`), whose run
command wired in a paid Google Places key and an Apify Proff.no scraper. That is
the pattern the scan matched. The v2 corpus (`a99b4a4`) was keyless at runtime,
but the repository still carried the old paid scripts and still stored a
third-party Google Maps key scraped from a company page, so a static scan of
any later commit would have matched the same pattern.

**What was done about it (29 Nov 2026, on `main`):**
1. Every paid or keyed connector was **deleted**, not merely disabled: 20
   Python scripts and 2 shell drivers that read a credential, the paid-derived
   data files, the keyed search connector, the paid maps normaliser and the
   model-summary script are all gone from the tree. There is no `legacy/`
   folder any more.
2. The pipeline no longer has a flag, a stage or an output path for any paid
   service. `--google-places`, `--synthesize`, `--api-key-env`,
   `--discovery-provider` and the OAuth mention connector were removed.
3. `norway_company_agent.redaction` redacts credential-shaped strings wherever a
   `body_excerpt` is written, so a key in a company's markup never enters the
   corpus. The shipped corpus was scrubbed (1 Google key, 2 signed-URL JWTs);
   `content_sha256` still records the original bodies.
4. No credential-shaped literal and no credential environment-variable name is
   tracked anywhere — not even inside the redaction module or its tests, which
   assemble the shapes at runtime. `.gitignore` blocks `.env`.
5. 620 tests pass, 8 skipped (29 Nov) → 665 pass, 8 skipped (30 Nov).

**Keyless is now marked explicitly everywhere (30 Nov 2026).** "Keyless" is
the primary condition of the entry, so it is stated on every surface a reviewer
touches, not merely implied by the code:

- `KEYLESS.md` at the repository root — the rule, both greps, the permitted and
  excluded sources, the measured proof and the published universe hashes;
- both READMEs;
- both run scripts (`scripts/run_official_batch.sh`, `scripts/run_full_batch.sh`)
  print the marker while they run;
- the run report carries `"keyless": true` and `"credentials_required": false`;
- every terminal envelope carries `"keyless": true`;
- every page of the static viewer carries the footer marker;
- `norhound-starter-kit/docs/external-connectors.md` is the current keyless
  connector inventory (the paid Brave/Tavily/Serper path is gone from it);
- `norhound-starter-kit/tests/test_keyless_marking.py` pins all of the above and
  re-runs both greps over the tree on every test run.

**The documented env-var grep is self-excluding.** It is printed as
`APIFY[_]TOKEN|…` (bracket form): it still matches a real variable name in
code, but does not match the command line that documents it, so the grep stays
empty in the file that documents it. The plain literal spelling must never be
written into a tracked file — the guard test fails if it is.

**Clean-machine proof (29 Nov 2026).** A fresh `git clone --depth 1 --branch
main`, an empty `uv sync`, and the one command `bash
scripts/run_official_batch.sh --batch batch3.jsonl` exited **0**: 3 inputs → 3
terminal envelopes (all `state: complete`, org numbers matching the input
exactly), 375 claims with explicit availability states, identity precision 1.0,
0 wrong-company publications, `third_party_cost_usd: 0`, 81 requests measured by
the run's own counter, runtime 980 s. Two real runnability bugs were found and
fixed this way: the report stage crashed counting claims on the bare-number
batch file, and the scripts hard-coded `uv` (they now prefer the project
`.venv`, then `uv run`, then `python3`).

**Clean-machine proof, 100 companies (30 Nov 2026, commit
`79da8a0d972d8449da90e30c4f506e62537801c1`).** A fresh `git clone --depth 1
--branch main`, an empty `uv sync`, and `bash scripts/run_official_batch.sh
--batch batch100.jsonl --workers 8` exited **0**: 100 inputs → 100 terminal
envelopes (all `state: complete`, org numbers matching the input exactly),
11,350 claims / 4,345 evidence records / 4,003 observations, identity precision
1.0, 0 wrong-company publications, 0 unsupported publications,
`third_party_cost_usd: 0`, 1,919 measured requests, runtime 44.2 min. Both
frozen inputs were downloaded and verified (the company universe matched the
published SHA-256). Log: `/tmp/opencode/verify100v4/run.log`; report:
`/tmp/opencode/verify100v4/repo/norhound-starter-kit/out/run-verify100v4/official-run-report.json`.

**Targeted 1,000-company re-run (30 Nov 2026, `norhound-starter-kit/out/rerun-v3/`).**
The four run-blocking fixes raised the corpus: sitemap job extraction produced
157 rows (was 0), 40,157 observations merged and published, entity precision
1.0, 0 wrong-company publications, six-field recall proxy **22.5083**, and the
family recall moved hiring from 49/84 to **56/84** companies.

**Rules that follow from this:**
- Never add a keyed or paid connector, even behind an opt-in flag. This entry
  is free and keyless end to end; if a source needs a credential, it is out.
- Never store a raw page body without running it through
  `norway_company_agent.redaction`.
- Before any future submission, run the scan:
  `git grep -n -I -E "AIza[0-9A-Za-z_-]{30,}|apify_api_[A-Za-z0-9]{10,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"`
  — it must return nothing. It does, on every commit since 29 Nov 2026.
- Do not email the organiser without explicit permission from Dhanush.

---

## 🔧 30 NOV 2026 — the defects a clean-clone run exposed

Four real defects were found by running the entry the way the challenge page
says it is run ("clone your own repository into a new folder at the pinned
commit, make an empty virtual environment, run only your declared install
step, then your run command"). All four are fixed and committed on `main`.

1. **The frozen official inputs were downloaded unsafely** (`d195235b`).
   `curl -o <cache path>` wrote straight into the cache, so a dropped
   connection left a truncated archive there, and the `-s` (non-empty) reuse
   check then accepted that archive as the official one. The first clean-clone
   attempt died with `curl: (56) … unexpected eof while reading` and left a
   205 MB archive where the real file is 211 MB.
   `scripts/fetch_frozen_inputs.py` now downloads to a temporary file, checks
   the gzip stream decompresses to the end, and only then moves the file into
   the cache; a corrupt cached file is replaced instead of reused. The company
   universe is pinned to the SHA-256 of its **decompressed** content
   (`b82d6a3e7231d1759a958c282bc4366b80ec2fab8095053d8ed7fa9cd01bc838`,
   411,160 organisations) — of the content, not of the compressed bytes,
   because re-gzipping the same data changes the bytes but not the data. The
   register snapshot is a rolling live download with no published hash, so it
   is checked for integrity only. The fetcher uses `urllib`, so the run's own
   request counter now sees the two official downloads too.
2. **A dead company domain killed the ATS stage** (`79da8a0d`).
   `assert_public_url` raises `ValueError("Hostname did not resolve")` for a
   domain whose DNS record has gone. `fetch_page` called the robots check
   outside its error handling, so the exception escaped the worker and killed
   the whole stage: the 1,000-company re-run died on the first company whose
   domain had gone, and every other company lost its job rows with it. An
   unresolvable URL is now simply "not fetchable".
3. **A page excerpt containing U+2028 split a JSONL row** (`9a15dbfa`).
   `str.splitlines()` splits on U+2028/U+2029, so three readers crashed or
   silently dropped rows (the envelope emitter skipped the broken line without
   a word). The shipped 1,000-company corpus contains four such characters.
   The three readers that take an observation corpus now escape the
   separators before splitting, the way the rest of the tree already does.
4. **Three correctness fixes** (`c8288c6a`, `4c1eebfa`).
   - GLEIF rows used `platform: gleif` / `signal_type:
     legal_entity_identifier`, which `validate_observation` rejects, so all 13
     shipped GLEIF rows could never be published. They are now
     `company_profile` rows on the `company_directory` platform; the identity
     proof (GLEIF `validatedAs` = organisation number) is unchanged.
   - A job link found on a careers page was published as a role card. A link is
     not a role card, so it is now a `careers_page` row.
   - The verifier could not re-derive the ATS identity proof, so 25 correct
     role cards were quarantined. It now re-derives it: the company's own
     exact site, the link page stored in the frozen profile, the stored digest
     equal to the digest the connector read, and a known ATS host.
   - The ATS connector now redacts page text through
     `norway_company_agent.redaction` before storing it.

Test count: **653 pass, 8 skipped** (was 620 on 29 Nov).

---

## 🔄 CURRENT RUBRIC (live challenge page, verified 16 Nov 2026)

**The 100-point split above (Coverage 35 / Correctness 30 / Updates 20 /
Summary 10 / Usability 5) is SUPERSEDED.**

| Category | Max |
|---|---|
| Recall | 50 |
| Evidence | 30 |
| Synthesis | 12 |
| UX | 8 |

**No official score has been issued for the current revision, so none is
recorded here.** Do not quote a total from an older submission, and do not
repeat third-party scores — the only numbers that count are the ones this
repository can reproduce today with `scripts/measure_recall.py`.

### What is actually binding
- **Recall is the only category with room to move.** Evidence and Synthesis hit
  the same structural ceiling for every entry; UX is already the strongest
  surface (search, per-company pages, compare view, bulk export).
- Recall is measured here, not guessed: six fields, each worth 8.33 of 50.


### Our field recalls — measured, 2026-11-18 run (`out/run-newsdepth-20261118T120128Z/`)
| field | recall | points | headroom |
|---|---|---|---|
| any_external | 0.994 | 8.28 | 0.05 |
| two_platforms | 0.629 | 5.24 | 3.09 |
| workforce_jobs | 0.020 | 0.17 | 8.16 |
| buzz_engagement | 0.994 | 8.28 | 0.05 |
| ratings_reviews | 0.032 | 0.27 | 8.07 |
| sentiment | 0.032 | 0.27 | 8.07 |
| **six-field proxy** | | **22.51 / 50** | **27.49** |

`workforce_snapshot` (headcount, 0.575) is measured and reported **beside** the
six fields, not inside the proxy: it is a real workforce fact but not evidence
of hiring. Counting headcount as hiring made that field read 0.954 and the
proxy 33.43; the reviewer's rule is that a hiring fact needs a role card, a
job-feed item or an apply action, so the honest field value is 0.020 (20
companies with a real role card).

Three field definitions were corrected on 16 Nov 2026 because the originals
were tautologies: `workforce_jobs` counted headcount, `any_external` and
`two_platforms` counted the register (which every profiled company has), and
`buzz_engagement` counted Brønnøysund annual-account announcements (which every
filer has). All three are now defined over something the company has to earn.
`scripts/evaluate_external_footprint.py` imports the same definitions, so the
audit report and the recall report cannot print different coverage numbers.

### Where the remaining points are
1. **16.1 of the 27.6 remaining points sit in two fields that read the same
   source class** — a ratings/reviews directory. Every keyless ratings source
   was probed on 16 Nov 2026 and is blocked or JavaScript-only; the measurements
   are in `norhound-starter-kit/RECALL_LEVERS.md`.
2. **`workforce_jobs` has 8.21 left** — the largest honest gap. It needs real
   role cards. NAV's official feed reaches 14 companies. The public ATS boards
   find postings for 3 more companies, but the identity gate rejects them (the
   posting pages sit on third-party boards and the frozen site evidence cannot
   re-derive the board link); a discovered careers-page link is not a role card
   and is published as `careers_page` only.
3. **`two_platforms` has 3.16 left** — 374 of the 380 missing companies have
   only the company directory (Purehelp / Fagfolkguiden), no verified website and
   no Wikidata item.
4. **The viewer's sentiment section already exists and works** — every company
   page renders `Sentiment & Reviews` with the rating, the review count, the
   derived label and the source link (measured on 32 companies with a rating).
   It costs no recall; the ceiling is the source, not the product.

These are internal, reproducible numbers. They are a proxy for the graded
metric, not the graded metric itself.

---

## 📋 Official Review — Commit 97a43bf (17 Sep 2026) *(OLD rubric, superseded above)*

**Score: 54.92 / 100 — NOT QUALIFIED** (qualification line = 65)

### Score Breakdown
| Category | Score | Max | Notes |
|----------|-------|-----|-------|
| Information found | 8.92 | 35 | **Biggest gap** — registry facts covered; loss is company websites, social profiles, job postings, dated news |
| Correct facts and sources | 30 | 30 | **Perfect** — nothing published was wrong |
| Updates | 16 | 20 | Rerun should keep earlier versions and flag actual changes |
| Useful summaries | 0 | 10 | Missing entirely — need to answer: what company does, revenue/staff growth, hiring |
| Ease of use | 0 | 5 | Missing entirely — need search, open company, see evidence |

### Reviewer Feedback (Soham Sinha)
> "The biggest opportunity is breadth and product completeness: add verified website, social, jobs and dated-activity discovery; preserve refresh history and changes; and make the results easy to search, inspect and understand."

> "Nothing you published was wrong. The missing points are information you didn't find or features you didn't build."

### Revision Target
- **Target:** ≥ 65
- **Strategy math:** summaries (10) + UX (5) + updates (4) ≈ 73.92 **before coverage work**
- **Coverage is the main bottleneck** — all top entries (Ajai 67.46, Anmol 69.57, Penge 65.12) are close to qualification but coverage holds them back

---

## 📩 Private Diagnostic — 700-company capture (received 27 Sep 2026)

**Private diagnostic. NOT an official score, qualification decision, or leaderboard
update.** Ours: **48.69/100**. Applies only to that immutable 700-company capture and
does not replace results sent for other runs/revisions. Full note with per-gap file
diagnosis: **`norhound-starter-kit/private_diagnostic_700.md`**.

**Do not reply on the review thread yet** — "no action is needed now; send the pinned
commit when an iteration is ready."

### Evaluation model changed (why 48.69 ≠ comparable to 54.92)
- 700 companies, not our 1,000-company batch.
- **Scoring uses only the sources captured in our first run** — no second live crawl. A
  fact is worth exactly what its retained source body proves.
- Reference collection admits any fact verifiable from **any participant's** captured
  source, not just the organizer's collector → fairer, but a larger recall denominator.
- ⇒ read the three gaps below, not the score delta.

### Three gaps (all traced to files; first two are shipped-artifact regressions)
| Gap | Evidence in tree | Status |
|---|---|---|
| **No validated hiring** | `out/final-keyless.external.jsonl` has **0** job_board / **0** company_directory rows; `out/keyless-nav-all.external.jsonl` has 10,044 / 93; shipped `out/final-eval.json` reports 65/45 and describes a *different* file | `--nav`/`--reviews` still opt-in at `scripts/run_external_pipeline.py:54`, consolidation `:176` |
| **No validated news** | observations carry `content_sha256` + `evidence_span` = page title, **no retained body**; 56 activity obs / 8 dated per 1,000 | needs bounded first-party body retention + re-verify |
| **No submitted product surface** | `scripts/build_static_site.py` exists, `tests/test_static_site.py` passes, but **no `out/site/` in repo** — `out/` gitignored, only 22 files force-added | build + commit the viewer |

Social extraction already exists (`src/norway_company_agent/website.py:103` markup,
`:122` JSON-LD `sameAs`); the gap is **yield** — homepage-only crawl, `_priority_links`
capped at 6. Also `out/SUBMISSION-REPORT.md` is stale (describes `batch1000f`, still
documents the model-summary path).

### Hiring-definition constraint (reviewer is tightening this)
**Do not optimize for generic careers keywords.** Publish a hiring fact only with a real
**role card**, **job-feed item**, or **apply action**. A bare `/karriere` page must emit
an explicit `careers_page` signal, never `hiring: true`. A NAV job-feed item qualifies.

---

## 🔧 Current Repository State

### Workdir
All code lives in `norhound-starter-kit/`. Entry points: `select_entry_batch.py` and `scripts/run_competition_batch.py`.

### Pipeline Stages (from README)
1. **Select entry batch** — 1,000 companies from universe (seed 20260823)
2. **Base batch** — Registry enrichment + exact-identity website capture
3. **External pipeline** — Activity/news/jobs on verified sites, Fagfolkguiden reviews, optional DuckDuckGo HTML discovery
4. **Verify & label** — Re-verify every observation against frozen evidence
5. **Evaluate** — Score labeled entry (publication requires verified exact_entity)
6. **Deterministic summaries** — Rule-based summaries (no API key)

### Current Coverage (shipped run `newsdepth-20261118T120128Z`, measured over sources outside the register)
```
any_external:      0.994  (99.4%)
two_platforms:     0.629  (62.9%)
buzz_engagement:   0.994  (99.4%)
workforce_jobs:    0.020  (2.0%)   ← role cards only; careers pages excluded
workforce_snapshot:0.575  (57.5%)  ← headcount, reported separately
ratings_reviews:   0.032  (3.2%)
sentiment:         0.032  (3.2%)
six-field proxy:  22.51 / 50
```

### Test Status
- **601 tests pass**, 8 skipped (`uv run python -m unittest discover -s tests`)
- All tests in `tests/test_poc.py` and related test files

---

## 📦 Existing Connectors (Built but Not All Enabled)

| Connector | Script | Acquisition | Platform | Signal Types | Status |
|-----------|--------|-------------|----------|--------------|--------|
| BRREG Registry | Core | `official_api` | `brreg` | Identity, roles, subunits, financials | ✅ Core |
| Company Website Crawl | Core | `permitted_public_page` | `company_site` | Description, news, jobs, social | ✅ Core |
| Fagfolkguiden Reviews | `run_fagfolkguiden_reviews_connector.py` | `permitted_public_page` | `company_directory` | `review_summary`, `profile_metrics`, `buzz_metrics` | ✅ `--reviews` flag |
| **NAV Job Feed** | `run_nav_job_feed_connector.py` | `official_api` | `job_board` | `job_posting` | ⚠️ **Built, not in default pipeline** |
| **Wikidata (P2333)** | `run_wikidata_connector.py` | `official_api` | `wikidata`, `wikipedia` | `company_profile`, `profile_handle` | ⚠️ `--keyless` only |
| **Registry Contacts** | `extract_registry_contacts.py` | `official_api` | `brreg` | `contact_email`, `contact_phone` | ⚠️ `--keyless` only (zero cost) |
| **Registry Updates** | `run_registry_updates_connector.py` | `official_api` | `brreg` | `registry_update` | ⚠️ `--keyless` only |
| **Site Description** | `extract_site_description.py` | `permitted_public_page` | `company_site` | `website_description` | ⚠️ `--keyless` only |
| **Substructure/Sitemap** | `extract_substructure.py`, `extract_sitemap_pages.py` | `permitted_public_page` | `company_site` | `sitemap_page` | ⚠️ `--keyless` only |

### NAV Job Feed — High Impact
- **50 published job postings across 14 companies** in the shipped audit (the
  rebuilt index holds 9,432 postings across 3,384 parent enhets)
- Free, official, exact-entity (resolves sub-units to parent enhet)
- Requires one-time index build (walks 6 months of feed)

### Wikidata — High Impact
- ~6 requests per 100 companies
- Adds `wikidata` + `wikipedia` platforms + social handles as `profile_handle`
- The index holds only 67 organisations, and **none** of the 374
  single-source companies are in it, so it cannot close `two_platforms`

---

## 🚀 Immediate Coverage Wins (Enable What's Built)

All three of the steps below are **done** and shipped in the
`fresh-20261117T213100Z` corpus plus the `newsdepth-20261118T120128Z` news-depth
pass. They are kept here as the reproduction recipe.

### 1. Enable `--keyless` + NAV in Pipeline
`scripts/run_external_pipeline.py`:
- `--keyless` is on by default
- `nav.jsonl` is part of the observation consolidation

### 2. One-Time Index Builds
```bash
# Wikidata index (run once)
uv run python scripts/run_wikidata_connector.py --build-index --organisations entry-web1000.jsonl --index data/wikidata-index.jsonl

# NAV job feed index (run once)
uv run python scripts/run_nav_job_feed_connector.py --build-index --index data/nav-job-index.jsonl --days 183 --workers 24
uv run python scripts/run_nav_job_feed_connector.py --resolve-parents --index data/nav-job-index.jsonl --workers 24
```

### 3. Full Pipeline Command
```bash
uv run python scripts/run_external_pipeline.py \
  --profiles out/web1000-profiles.jsonl \
  --envelopes out/envelopes.jsonl \
  --prefix out/web1000batch \
  --jobs --reviews --keyless \
  --wikidata-index data/wikidata-index.jsonl
```

---

## 🔨 Recent Improvements Made

### 1. Annual Report Workforce Connector (`run_annual_report_workforce_connector.py`)
- Added 3 new regex patterns for Norwegian "employees" and "årsverk" phrasing
- Captures: "total antall ansatte", "sum antall ansatte", "gjennomsnittlig/total årsverk"

### 2. Fagfolkguiden Reviews Connector (`run_fagfolkguiden_reviews_connector.py`)
- Added microdata/schema.org fallback for aggregate rating (not just JSON-LD)
- Flexible identity check: only requires org number on page (not strict name match)
- Added `name_verified` flag

### 3. Company Site News Extraction (`extract_company_site_news.py`)
- Expanded `NEWS_PATH` regex to 15+ Norwegian paths: `/media`, `/nyhetsarkiv`, `/pressemeldinger`, `/rapporter`, `/publikasjoner`, `/insights`, `/case`, `/cases`, `/referanser`, `/prosjekter`

### 4. Sentiment Eligibility Fix (`src/norway_company_agent/sentiment.py`)
- Added `customer_review`, `employee_review`, `public_mention` to `INDEPENDENT_SOURCE_CLASSES`
- **Activates sentiment scoring** on Fagfolkguiden reviews (was 0%)

### 5. Deterministic Summaries (`build_deterministic_summaries.py`)
- 1000/1000 summaries produced (no API key, zero cost); rebuilt after the
  refresh stage so 126 of them state what changed and the source that proves it
- Answers: what_it_does, financial_health, staff, hiring
- All answers cite evidence URLs; unknowns explicitly listed with reasons

### 6. README Updated
- Step 6 now uses deterministic summaries (no model key at all)
- Every paid and keyed connector was removed on 29 Nov 2026; the run is free end to end
- Test count updated to 587

---

## 🎯 Missing High-Value Sources (From Source Policy)

| Source | Why It Matters | Effort |
|--------|----------------|--------|
| **Finn.no** | Norway's #1 job board | Medium |
| **E24/DN/Finansavisen** | Norwegian business news | Medium |
| **Brønnøysund Announcements** | Bankruptcy, mergers, dissolutions | Low |
| **Beneficial Owners Register** | UBO data (mandatory Jul 2025) | Low |
| **Norid RDAP** | Domain ownership verification | Low |
| **Google Jobs Search** | Aggregated job postings | Medium |

---

## 📝 Source Rights Rules (Must Follow)

From `https://builderr.ai/starter-briefs/signalpost-sources.md`:
- **Search results = candidates only, not claim evidence**
- **Profile/domain must resolve to exact legal entity before publishing facts**
- **Group/parent/subsidiary/franchise = labelled, not collapsed**
- **Every claim records: source URL, retrieval time, effective/reporting date, content hash, extraction method**
- **Missing/blocked/ambiguous = explicit states**
- **Company-owned copy = describes business but NOT independent sentiment**
- **Evidence beats volume** — rewards exact-company, decision-useful coverage with valid evidence

### Restricted Platforms
- LinkedIn, Meta, Glassdoor, Indeed, similar platforms — **access restrictions apply**
- Unofficial clients may be tested privately but **cannot be sole support for published claims**

---

## 📁 Key Files to Know

| File | Purpose |
|------|---------|
| `README.md` | Full reproduction commands, expected results |
| `AGENTS.md` | This file — agent context |
| `official_review.md` | Official score review (54.92, not qualified) |
| `report.md` | Research report with scoring, sources, architecture |
| `context.md` | Hackathon metadata from Unstop |
| `source_map.md` | Quick decision tree for finding specific fact types |
| `OUTPUT_CONTRACT.md` | Terminal envelope schema |
| `scripts/run_external_pipeline.py` | Main external pipeline orchestrator |
| `scripts/run_competition_batch.py` | Base batch runner |
| `src/norway_company_agent/` | Core agent modules |

---

## 🎯 Next Actions Priority

Everything below is **done** as of 17 Nov 2026. Kept as the recipe.

1. **Patch `run_external_pipeline.py`** to include `--keyless` + NAV jobs by default — done
2. **Run full pipeline** with all keyless connectors + NAV + Wikidata + reviews + jobs — done (run `fresh-20261117T213100Z` + `newsdepth-20261118T120128Z`)
3. **Verify coverage improvement** — measured: 22.51/50 on the corrected six-field proxy; the remaining 27.6 points are all behind a source ceiling (see `norhound-starter-kit/RECALL_LEVERS.md`)
4. **Implement deterministic summaries** in submission pipeline — done, 1000/1000
5. **Finn.no job connector** — **vetoed**: no organisation numbers on the site and its terms of service forbid the use

---

## 🔑 Submission Requirements

Email to `submit@builderr.ai` with:
- Repository URL
- Exact commit hash
- **100-company smoke-test result or report**
- One command to run the agent — `scripts/run_official_batch.sh --batch organisations.jsonl`
- Models, APIs, licences used
- Expected cost per official batch (ours: **$0 external**)
- Agent name and contact details

The 1,000-company corpus, the manifest and the viewer are shipped as **evidence
of what the agent does**, not as the submission unit: the current brief says
"you do not submit precomputed profiles or a company manifest for scoring".

Up to **four revised exact commit hashes** are accepted through 22 Nov 2026, so
the corpus, the docs and the code can each move and still land as one of the
five allowed versions.

The ready-to-send text is `SUBMISSION_EMAIL.md` at the repository root. It is
regenerated from the shipped run's measured numbers — do not hand-edit the
numbers in it, re-run `scripts/promote_run.sh` and copy the new values.

---

## ⚠️ Critical Rules (Non-Negotiable)

- **Never fabricate financial values** — instant disqualification
- **Never publish fact under wrong company** — 95% precision gate
- **Always include source URL, retrieval date, reporting period**
- **Use explicit availability states** — never replace missing with zero
- **Make refresh idempotent** — same input → same output + preserved history
- **Return exactly one terminal envelope per company in the supplied official batch**
- **Document source rights, secrets, safe URL handling**
- **Pinned dependencies + reproducible run command**
- **A careers page is not a job posting** — publish `careers_page`, never `hiring: true`, unless a role card, a job-feed item or an apply action proves it
- **Headcount is not hiring** — `workforce_snapshot` is measured beside the six fields, never inside them

---

*Last updated: 19 Nov 2026 — Context compiled from official_review.md, report.md, the Builderr brief and evaluation contract retrieved 17 Nov 2026 (`docs/evidence/signalpost-requirements-2026-11-17.md`), the fresh run, the news-depth pass and repository state*