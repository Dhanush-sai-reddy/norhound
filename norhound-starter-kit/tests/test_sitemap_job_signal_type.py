"""A job link found on a careers page is a careers page, not a role card.

`scripts/extract_jobs_from_sitemap.py` emitted `signal_type: "job_posting"` for
a bare link discovered on the company's own careers page. The shipped strategy
`jobs_feed_discovery` is deliberately absent from `ROLE_TRUSTED_STRATEGIES`
(`scripts/emit_contract_envelope.py`), so such a row can reach the
`job_posting` claim branch and be published as if it were an open role.

The challenge's rule is explicit: publish a hiring fact only with a real role
card, a job-feed item or an apply action. A careers page is published as
`careers_page`; the link itself is evidence that the company has a careers
section, nothing more.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scripts.extract_jobs_from_sitemap import extract_jobs_from_page  # noqa: E402

ORG = "923609016"

PROFILE = {
    "organisation_number": ORG,
    "name": "NORDIC EXAMPLE AS",
    "website": "example.no",
    "evidence": {
        "website": {
            "status": "available",
            "source_url": "https://example.no/",
            "value": {
                "final_url": "https://example.no/",
                "identity_assessment": {"status": "exact", "score": 0.95, "publishable": True},
            },
        }
    },
}

HTML = """
<html><head><title>Karriere</title></head><body>
<h1>Karriere hos oss</h1>
<p>Vi ansetter folk. Se stillingene vare:</p>
<a href="/ledige-stillinger/senior-konsulent">Senior konsulent</a>
</body></html>
"""


class SitemapJobSignalTypeTests(unittest.TestCase):
    def test_a_bare_job_link_is_published_as_a_careers_page(self) -> None:
        rows = extract_jobs_from_page(
            PROFILE,
            "https://example.no/karriere/",
            HTML,
            HTML.encode("utf-8"),
            "https://example.no/karriere/",
        )
        self.assertTrue(rows, "the careers link must still be recorded")
        for row in rows:
            self.assertEqual(row.get("signal_type"), "careers_page")

    def test_the_row_records_the_careers_page_url_as_evidence(self) -> None:
        rows = extract_jobs_from_page(
            PROFILE,
            "https://example.no/karriere/",
            HTML,
            HTML.encode("utf-8"),
            "https://example.no/karriere/",
        )
        for row in rows:
            metrics = row.get("metrics") or {}
            self.assertEqual(metrics.get("career_page_url"), "https://example.no/karriere/")


if __name__ == "__main__":
    unittest.main()
