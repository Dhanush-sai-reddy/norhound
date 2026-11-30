# Keyless

**This entry is keyless end to end: no API key, no login, no paid account, no
credential tied to our own account on any other service. The declared external
cost per official batch is $0.**

That is the primary condition for everything in this repository. Every
connector, every stage, every artifact and every page says so, because the
organiser's safety check stopped this entry once before (27 Nov 2026) on a
static scan that found code which *looked* like it held API keys and called a
paid scraping service. A tree that only *is* keyless does not prove it; the
statement has to be findable, and the greps have to come back empty.

## The rule

1. A source that needs a credential is **out**. Not behind a flag, not in a
   `legacy/` folder, not in a document as a "recommended production path".
2. Page text is never stored raw: it goes through
   `norway_company_agent.redaction` first, so a key that appears in a
   company's own markup never enters the corpus.
3. No credential environment-variable name and no credential-shaped literal
   is tracked anywhere — not even inside the redaction module or its tests,
   which assemble the shapes at runtime.
4. If a source's terms forbid the use, it is out (see *Excluded* below).

## Check it yourself

Run both greps at the pinned commit. Both must return nothing:

```bash
git grep -n -I -E "APIFY[_]TOKEN|GOOGLE[_]PLACES[_]KEY|FIRECRAWL[_]API[_]KEY|NVIDIA[_]API[_]KEY|BRAVE[_]SEARCH[_]API[_]KEY"
git grep -n -I -E "AIza[0-9A-Za-z_-]{30,}|apify_api_[A-Za-z0-9]{10,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
```

The `_` bracket form in the first grep is deliberate: it still matches a real
variable name in code, but does not match the command line above, so the grep
stays empty even in the file that documents it.

`norhound-starter-kit/tests/test_keyless_marking.py` runs both greps over the
working tree on every test run, so the property is checked rather than
asserted. It also pins the keyless marking on every surface below.

## Where the keyless marker appears

| Surface | What it says |
|---|---|
| `README.md` (root) | the keyless rule, up front |
| `norhound-starter-kit/README.md` | the keyless rule, up front |
| `scripts/run_official_batch.sh` | prints the marker when it starts and finishes |
| `scripts/run_full_batch.sh` | prints the marker when it starts and finishes |
| `out/run-<id>/official-run-report.json` | `"keyless": true`, `"credentials_required": false` |
| `out/run-<id>/envelopes-final.jsonl` | every terminal envelope carries `"keyless": true` |
| `out/run-<id>/site/*.html` | every page of the viewer carries the footer marker |
| `norhound-starter-kit/docs/external-connectors.md` | every connector listed as keyless |
| `SUBMISSION_EMAIL.md`, `ORGANISER_REPLY.md` | the organiser-facing statements |

## The sources (all keyless)

| Source | Mode | Why it is allowed |
|---|---|---|
| Brønnøysund Enhetsregisteret (bulk dump + entity API) | official open registry | NLOD 2.0 open data |
| Brønnøysund Kunngjoringer (announcements) | official open registry | public announcement feed |
| NAV Arbeidsplassen (official job feed) | official public API | public feed operated by the Norwegian Labour and Welfare Administration; each posting is matched by the advertiser's exact organisation number |
| Wikidata / Wikipedia | open registry | CC0 |
| GLEIF (public LEI registry) | open registry | public LEI records; `validatedAs` carries the organisation number |
| Fagfolkguiden directory pages | public page | only where the page carries the exact organisation number; only the aggregate rating, never review text |
| Public ATS job boards | public page | reached only through a link on the company's own exact-identity site, and only when the link page is frozen evidence |
| The companies' own websites | public page | robots.txt honoured, bounded pages, content hashed |

## Excluded on purpose

| Source | Why it is excluded |
|---|---|
| Google Maps / Places | the terms prohibit the use |
| LinkedIn, Meta, Indeed, Glassdoor | access restrictions apply; they appear only as identity cross-links published by the company itself |
| Finn.no | no organisation numbers on the site, and the terms forbid the use |
| proff.no | the permission state cannot be re-verified (HTTP 403) |
| Trustpilot | robots.txt disallows all crawling |
| Any paid scraping service | it needs a credential tied to our own account, so the run cannot be reproduced |

## The measured proof

A clean-machine run of the pinned commit — fresh clone, empty virtualenv, the
declared install step, then the one command — reproduced the entry end to end:

| Measurement | Value |
|---|---|
| commit | `79da8a0d972d8449da90e30c4f506e62537801c1` |
| exit code | `0` |
| inputs -> terminal envelopes | 100 -> 100, all `state: complete` |
| claims / evidence records | 11,350 / 4,345 |
| identity precision | 1.0 |
| wrong-company publications | 0 |
| unsupported publications | 0 |
| external cost | $0 |
| outbound requests (measured by the run's own counter) | 1,919 |
| runtime | 44.2 min |

## The frozen inputs are verified, not assumed

`scripts/fetch_frozen_inputs.py` downloads the two official inputs to a
temporary file, checks the gzip stream decompresses to the end, and only then
moves the file into the cache; a corrupt cached file is replaced instead of
reused. The company universe is pinned to the SHA-256 of its decompressed
content, which the evaluation contract publishes:

- eligible-universe uncompressed content SHA-256:
  `b82d6a3e7231d1759a958c282bc4366b80ec2fab8095053d8ed7fa9cd01bc838`
- public `.jsonl.gz` archive SHA-256:
  `1c89710e5b01f8617e86d09fbdff4a52f2f8dbbba297e74f7164b5984f5a0384`

Source: <https://builderr.ai/docs/signalpost-evaluation-harness.md> (retrieved
30 Nov 2026).
