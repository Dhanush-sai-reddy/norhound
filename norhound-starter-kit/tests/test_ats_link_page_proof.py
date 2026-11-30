"""The ATS connector must prove the board link with frozen evidence.

A job board is a third-party host, so the verifier cannot compare its domain
with the company's website domain. The basis is instead the link published on
the company's own exact-identity site, and that basis is only re-derivable when
the link page is stored in the frozen profile and the bytes the connector read
are the bytes the crawl stored.

`run_ats_jobs_connector.py` therefore records the link page's digest, and
refuses to emit rows when the page is not stored evidence or has changed since
the crawl.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scripts import run_ats_jobs_connector as ats  # noqa: E402

ORG = "923609016"
DIGEST = "b" * 64
ATS_HTML = "<html><a href='https://x.teamtailor.com/jobs'>jobs</a></html>"


def _profile(pages: list[dict] | None = None, *, status: str = "exact") -> dict:
    stored = pages if pages is not None else [
        {
            "url": "https://example.no/karriere/",
            "title": "Karriere",
            "main_text_excerpt": "Vi ansetter folk.",
            "content_sha256": DIGEST,
        }
    ]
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
                    "identity_assessment": {"status": status, "score": 0.95, "publishable": True},
                    "pages": stored,
                },
            }
        },
    }


class _FakeAts:
    """Stand-in for the ATS provider: one role on a known board."""

    def __init__(self, connector) -> None:
        self.connector = connector

    def find_ats(self, html):
        import re

        return re.search(r"https://x\.teamtailor\.com/jobs", html)

    def teamtailor_json_jobs(self, slug):
        return [{"title": "Senior konsulent", "url": "https://x.teamtailor.com/jobs/42", "posted": "2026-11-20", "feed_company": "Nordic Example"}]

    def teamtailor_jobs(self, slug):
        return []


class ConnectorProofTests(unittest.TestCase):
    def _run(self, profile: dict) -> list[dict]:
        connector = ats
        original_fetch = connector.fetch_page
        original_json = connector.teamtailor_json_jobs
        original_html = connector.teamtailor_jobs
        try:
            connector.fetch_page = lambda url, *a, **k: (
                ATS_HTML if "karriere" in url else "<html></html>",
                DIGEST,
                url,
            )
            connector.teamtailor_json_jobs = _FakeAts(connector).teamtailor_json_jobs
            connector.teamtailor_jobs = _FakeAts(connector).teamtailor_jobs
            return connector.process(profile)
        finally:
            connector.fetch_page = original_fetch
            connector.teamtailor_json_jobs = original_json
            connector.teamtailor_jobs = original_html

    def test_a_row_records_the_link_page_digest(self) -> None:
        rows = self._run(_profile())
        self.assertTrue(rows, "a stored link page must produce a role card")
        proof = rows[0]["identity_proof"][0]
        self.assertEqual(proof["type"], "linked_from_verified_site")
        self.assertEqual(proof["ats_link_page_sha256"], DIGEST)
        self.assertEqual(proof["ats_link_page"].rstrip("/"), "https://example.no/karriere")

    def test_a_link_page_that_is_not_frozen_evidence_yields_no_rows(self) -> None:
        self.assertEqual(self._run(_profile(pages=[])), [])

    def test_a_link_page_that_changed_after_the_crawl_yields_no_rows(self) -> None:
        profile = _profile()
        profile["evidence"]["website"]["value"]["pages"][0]["content_sha256"] = "c" * 64
        self.assertEqual(self._run(profile), [])

    def test_page_text_is_redacted_before_it_is_stored(self) -> None:
        """A role description can carry a credential-looking string; it must not be stored."""
        secret = "AIza" + "A" * 35
        connector = ats
        original_fetch = connector.fetch_page
        original_json = connector.teamtailor_json_jobs
        original_html = connector.teamtailor_jobs
        try:
            connector.fetch_page = lambda url, *a, **k: (
                ATS_HTML if "karriere" in url else "<html></html>",
                DIGEST,
                url,
            )
            connector.teamtailor_json_jobs = lambda slug: [{
                "title": "Senior konsulent",
                "url": "https://x.teamtailor.com/jobs/42",
                "posted": "2026-11-20",
                "feed_company": "Nordic Example",
                "description": f"Sign in with {secret}",
            }]
            connector.teamtailor_jobs = lambda slug: []
            rows = connector.process(_profile())
        finally:
            connector.fetch_page = original_fetch
            connector.teamtailor_json_jobs = original_json
            connector.teamtailor_jobs = original_html
        self.assertTrue(rows)
        stored = json.dumps(rows[0], ensure_ascii=False)
        self.assertNotIn(secret, stored)
        self.assertIn("[redacted:", stored)


if __name__ == "__main__":
    unittest.main()
