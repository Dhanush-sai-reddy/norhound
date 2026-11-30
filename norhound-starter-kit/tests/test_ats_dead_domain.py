"""One dead domain must not stop the ATS stage.

`assert_public_url` raises `ValueError("Hostname did not resolve")` when a
company's domain has no DNS record any more. `fetch_page` called the robots
check outside its error handling, so the exception escaped the worker and
killed the whole stage: the 1,000-company re-run died on the first company
whose domain had gone, and every other company lost its job rows with it.

A domain that cannot be resolved is simply a company with no ATS evidence.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scripts import run_ats_jobs_connector as ats  # noqa: E402

ORG = "923609016"


def _profile() -> dict:
    return {
        "organisation_number": ORG,
        "name": "NORDIC EXAMPLE AS",
        "website": "example.no",
        "evidence": {
            "website": {
                "status": "available",
                "source_url": "https://example.no/",
                "value": {
                    "final_url": "https://example.no/",
                    "content_sha256": "a" * 64,
                    "identity_assessment": {"status": "exact", "score": 0.95, "publishable": True},
                    "pages": [
                        {
                            "url": "https://example.no/karriere/",
                            "title": "Karriere",
                            "main_text_excerpt": "Vi ansetter folk.",
                            "content_sha256": "b" * 64,
                        }
                    ],
                },
            }
        },
    }


class DeadDomainTests(unittest.TestCase):
    def _with_unresolvable_domain(self, function):  # noqa: ANN001, ANN201
        original = ats._robots_allowed
        try:
            def boom(url, timeout=8.0):  # noqa: ANN001, ANN202
                raise ValueError("Hostname did not resolve")

            ats._robots_allowed = boom
            return function()
        finally:
            ats._robots_allowed = original

    def test_fetch_page_returns_nothing_when_the_domain_does_not_resolve(self) -> None:
        result = self._with_unresolvable_domain(
            lambda: ats.fetch_page("https://example.no/karriere/")
        )
        self.assertEqual(result, (None, None, None))

    def test_a_dead_domain_yields_no_rows_instead_of_stopping_the_stage(self) -> None:
        rows = self._with_unresolvable_domain(lambda: ats.process(_profile()))
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
