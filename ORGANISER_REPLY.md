Subject: Re: Your Signalpost entry: why it wasn't scored

Hi Soham,

Thanks for the clear explanation. Your scan was right to flag, and stopping
was the right call.

The pattern it matched was real. The October run command (24fb6d6) wired a
paid Google Places key and an Apify Proff.no scraper, and later commits still
carried those scripts in the tree, so a static scan of any of them looked the
same. One company's own page had also published a third-party key in its
markup, and our stored evidence had copied the key.

**The entry is now free and keyless end to end.**

- Every paid or keyed connector is deleted, not switched off: 20 Python scripts
  and 2 shell drivers that read a credential, the paid-derived data files, the
  keyed search connector, the paid maps normaliser and the model-summary script.
  There is no `legacy/` folder any more, and the pipeline has no flag, stage or
  output path for any paid service.
- No credential environment variable is read anywhere, and no credential-shaped
  literal is tracked anywhere. Both greps return nothing at
  `52f8b51058e72f40e54125a760fd0e74b0463d66` (the current tip of `main`):

      git grep -n -I -E "APIFY[_]TOKEN|GOOGLE[_]PLACES[_]KEY|FIRECRAWL[_]API[_]KEY|NVIDIA[_]API[_]KEY|BRAVE[_]SEARCH[_]API[_]KEY"
      git grep -n -I -E "AIza[0-9A-Za-z_-]{30,}|apify_api_[A-Za-z0-9]{10,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"

  (The `_` bracket spelling still matches a real variable name in code, but does
  not match the command line above, so the grep stays empty in the file that
  documents it.) `norhound-starter-kit/tests/test_keyless_marking.py` re-runs
  both greps over the tree on every test run.

- Credential-shaped strings are redacted before any page text is stored, and
  the shipped corpus is scrubbed (1 Google key, 2 signed-URL JWTs). Content
  hashes still record the original bodies.

**It installs and runs clean from a fresh clone** — new folder, pinned commit,
empty virtualenv, the declared install step, then your one command:

    git clone https://github.com/Dhanush-sai-reddy/norhound.git
    cd norhound
    git checkout 52f8b51058e72f40e54125a760fd0e74b0463d66
    cd norhound-starter-kit
    uv sync
    bash scripts/run_official_batch.sh --batch organisations.jsonl

That is exactly how I tested it: a fresh clone, an empty virtualenv, `uv sync`,
then your one command. On a 100-company batch at
`79da8a0d972d8449da90e30c4f506e62537801c1` (the tip at the time of that run —
the only commit since is `52f8b510`, which adds the keyless markers and the
documentation and changes no pipeline behaviour):

| | |
|---|---|
| exit code | `0` |
| inputs -> terminal envelopes | 100 -> 100, all `state: complete`, organisation numbers matching the input exactly |
| claims / evidence records | 11,350 / 4,345 |
| identity precision | 1.0 |
| wrong-company publications | 0 |
| unsupported publications | 0 |
| external cost | $0 (no paid service, no key) |
| outbound requests | 1,919, counted by the run's own counter |
| runtime | 44.2 min |

Four real bugs surfaced during that clean-clone test and are fixed in the
pinned commit: the frozen inputs were downloaded unsafely (now atomic, with a
gzip integrity check and a published SHA-256 pin on the company universe), one
dead company domain could kill a stage, a page excerpt containing U+2028 split
a JSONL row, and three schema/verification defects were corrected.

The run report (`out/run-<id>/official-run-report.json`), every terminal
envelope and every page of the viewer now carry an explicit `"keyless": true`
marker, and the rule itself is stated in `KEYLESS.md` at the repository root.

**Could the entry be run before the 1 December close?** This is not a new entry
and not a revision request: it is the same submission, being run once, with no
credential and no paid service involved anywhere in the run. If a re-run is
not possible before the close, no problem — tell me what you would need and I
will have it ready for the next round.

Thanks,
Dhanush
