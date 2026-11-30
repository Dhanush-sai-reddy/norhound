"""The whole-run script must cover every stage of the Signalpost pipeline.

The repository documented the pipeline as a list of `uv run python ...`
commands in the README, which meant a 1,000-company run had to be driven by
hand and could silently stop after any stage. `scripts/run_full_batch.sh` is
the single executable that runs every stage in order, and this test pins the
stage list so a stage cannot be dropped without failing the suite.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_full_batch.sh"


def _script_text() -> str:
    return SCRIPT.read_text(encoding="utf-8")


class FullBatchScriptTests(unittest.TestCase):
    def test_the_script_exists_and_is_executable(self) -> None:
        self.assertTrue(SCRIPT.exists())
        self.assertTrue(SCRIPT.stat().st_mode & 0o111, "run_full_batch.sh must be executable")

    def test_the_script_declares_every_required_stage(self) -> None:
        text = _script_text()
        required = [
            "select_entry_batch.py",
            "run_competition_batch.py",
            "build_registry_domain_index.py",
            "promote_registry_declared_sites.py",
            "run_external_pipeline.py",
            "merge_external_outputs.py",
            "purge_wrong_company_probes.py",
            "verify_and_label_observations.py",
            "evaluate_external_footprint.py",
            "emit_contract_envelope.py",
            "build_deterministic_summaries.py",
            "build_static_site.py",
            "measure_recall.py",
        ]
        for stage in required:
            self.assertIn(stage, text, f"{stage} stage missing from run_full_batch.sh")

    def test_the_script_is_fail_fast(self) -> None:
        self.assertRegex(_script_text(), r"set\s+-[a-z]*e")

    def test_no_stage_requires_an_api_key(self) -> None:
        """No stage may be handed a credential.

        A comment may name a key to say it is *not* needed; what must not
        appear is an actual credential being passed to a stage or exported
        into the environment.
        """
        text = _script_text()
        code = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        )
        # Assembled at runtime: no credential-shaped token is tracked here.
        for forbidden in (
            "FIRECRAWL" + "_API_KEY",
            "GOOGLE" + "_PLACES_KEY",
            "NVIDIA" + "_API_KEY",
            "BRAVE" + "_API_KEY",
            "REDDIT" + "_CLIENT_ID",
            "REDDIT" + "_CLIENT_SECRET",
        ):
            self.assertNotIn(forbidden, code, f"{forbidden} would make the run keyed")
        self.assertNotIn("--api-key-env", code)
        self.assertNotRegex(code, r"export\s+\w*KEY")

    def test_the_script_states_that_no_credential_is_needed(self) -> None:
        self.assertIn("WITHOUT an API key", _script_text())

    def test_the_script_documents_the_keyless_sources_it_uses(self) -> None:
        text = _script_text()
        self.assertIn("keyless", text.lower())

    def test_a_smaller_batch_can_be_run_from_an_existing_manifest(self) -> None:
        """The 1,000-company floor belongs to the submission, not to the pipeline.

        `select_entry_batch.py` refuses to emit fewer than 1,000 entries because
        a submission must cover 1,000 companies. That constraint must not stop
        the pipeline itself from running on a smaller manifest, so the script
        accepts an existing manifest and derives the expected count from it.
        """
        text = _script_text()
        self.assertIn("ENTRY_MANIFEST", text)
        self.assertIn("expected_count", text)

    def test_the_verification_stages_use_the_rescued_profiles(self) -> None:
        """A rescued homepage must survive the verification stages.

        The browser rescue rewrites the website evidence of the profiles it
        recovers. The verifier re-derives identity from the frozen profile, so
        if the later stages still read the pre-rescue profiles, every rescued
        observation is verified against a profile that no longer exists and is
        dropped. The stages must therefore read `$PROFILES`, which points at
        the rescued file whenever the rescue produced one.
        """
        text = _script_text()
        # Only the external pipeline itself is handed the pre-rescue file.
        self.assertEqual(text.count('--profiles "$OUT/profiles-promoted.jsonl"'), 1)
        # purge, verify, evaluate, envelopes and the recall measurement read $PROFILES.
        self.assertGreaterEqual(text.count('--profiles "$PROFILES"'), 5)
        self.assertIn("batch-rescued-profiles.jsonl", text)

    def test_the_annual_report_worker_count_is_configurable(self) -> None:
        """The annual-report stage is the run's longest stage.

        It downloads and OCRs a full annual report per company. The default
        one-hour stage budget killed the 1,000-company run after 276 cached
        PDFs, so the worker count must be tunable from the environment instead
        of being hard-coded to three.
        """
        text = _script_text()
        self.assertIn('WORKFORCE_WORKERS="${WORKFORCE_WORKERS:-8}"', text)
        self.assertIn('--workforce-workers "$WORKFORCE_WORKERS"', text)

    def test_the_default_run_keeps_the_reviews_connector(self) -> None:
        """Fagfolkguiden is the only keyless source of a scored rating.

        It yields 32 of 1,000 companies with a rating and costs ~46 min per
        1,000 companies, which is 0.032 of both ratings_reviews and sentiment.
        Disabling it by default would drop those points for no time saving that
        matters at 100 companies.
        """
        self.assertNotIn("--no-reviews", _script_text())

    def test_the_default_run_skips_the_annual_report_ocr_stage(self) -> None:
        """The OCR stage measured 3 h 22 min per 1,000 companies and 0 points.

        It may only be switched on by the SLOW_STAGES branch, never by the
        default invocation.
        """
        text = _script_text()
        self.assertNotIn("--no-workforce-pdf", text)
        enabling = [line for line in text.splitlines() if "--workforce-pdf" in line]
        self.assertTrue(enabling, "SLOW_STAGES must be able to enable the OCR stage")
        for line in enabling:
            self.assertIn("SLOW_FLAGS", line, "only the SLOW_STAGES branch may enable the OCR stage")

    def test_the_pipeline_parser_defaults_the_ocr_stage_off(self) -> None:
        """A direct pipeline invocation must not start the 3 h OCR stage."""
        text = (ROOT / "scripts" / "run_external_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("parser.set_defaults(workforce_pdf=False)", text)
        self.assertIn('"--workforce-pdf"', text)

    def test_the_merge_reads_only_real_connector_outputs(self) -> None:
        """The merge must not take back its own derived files.

        `"$OUT"/batch.*.jsonl` also matches four files that are not connector
        outputs:
          * batch.keyless.jsonl  — the concatenation of the keyless parts
          * batch.external.jsonl  — the consolidated corpus
          * batch.enriched.jsonl  — one row per company: an ENVELOPE
          * batch.labels.jsonl    — one row per observation: a LABEL

        A label row and its observation share an id and the merge keeps the
        first row it sees for an id, so a label row can silently displace the
        observation it belongs to, and an envelope row lands in a corpus of
        observations.
        """
        text = _script_text()
        code = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        )
        self.assertNotIn('"$OUT"/batch.*.jsonl', code)
        self.assertIn("batch.$tag.jsonl", code)
        for derived in ("batch.external.jsonl", "batch.enriched.jsonl", "batch.labels.jsonl"):
            self.assertNotIn(f'"{derived}"', code)

    def test_the_merge_stamps_an_observation_date_on_every_fact(self) -> None:
        """A fact with no date cannot be shown to have been observed on a day."""
        self.assertIn("--stamp-observed-at", _script_text())

    def test_the_run_writes_the_canonical_artifact_names(self) -> None:
        """One command must produce exactly the files the package is built from.

        `scripts/promote_run.sh` copies `external-final.jsonl`,
        `labels-final.jsonl`, `eval-final.json`, `measure-final.json` and
        `measure-family-final.json`. A run that wrote different names could
        not be promoted without hand-renaming files, which is how a package
        ends up holding one run's envelopes and another run's audit.
        """
        text = _script_text()
        for name in (
            "external-final.jsonl",
            "labels-final.jsonl",
            "eval-final.json",
            "measure-final.json",
            "measure-family-final.json",
        ):
            self.assertIn(name, text, f"{name} missing from run_full_batch.sh")

    def test_the_run_measures_the_family_recall(self) -> None:
        """The per-family report is part of the shipped package."""
        self.assertIn("measure_family_recall.py", _script_text())

    def test_the_official_inputs_are_fetched_through_the_verified_fetcher(self) -> None:
        """A download that dies mid-transfer must not become the official input.

        `curl -o <cache path>` writes straight into the cache, so a dropped
        connection leaves a truncated archive there, and the `-s` (non-empty)
        reuse check then accepts that archive as the official one. The run must
        go through the fetcher, which validates the archive and only then moves
        it into the cache.
        """
        code = "\n".join(
            line for line in _script_text().splitlines() if not line.lstrip().startswith("#")
        )
        self.assertIn("fetch_frozen_inputs.py", code)
        self.assertNotIn("curl", code, "the run must not write a download straight into the cache")


if __name__ == "__main__":
    unittest.main()
