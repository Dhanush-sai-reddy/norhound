"""A job board reached from the company's own site is publishable — if the link is frozen evidence.

`scripts/run_ats_jobs_connector.py` reaches an ATS board only through a link
published on the company's *exact-identity* site, and records that basis as
`identity_proof: [{"type": "linked_from_verified_site", ...}]`. The verifier
did not understand that proof: `source_domain_matches` compares the board's
registered domain with the company's website domain, so every ATS row was
quarantined. Measured on the shipped 1,000-company corpus: 25 rows, 0
published, while 23 of them point at a link page that *is* stored in the frozen
profile.

The proof must stay re-derivable from frozen evidence. A row is accepted only
when every one of these holds:

1. the company's website evidence is available and its identity gate publishes,
2. the proof's company site and link page both live on the register-declared
   domain of this profile,
3. the frozen profile stores the link page itself,
4. the stored page's `content_sha256` equals the hash the connector recorded
   for the page it read (the bytes must be the same evidence),
5. the observation's source host is a known applicant-tracking-system host.

Anything else stays rejected — a board nobody linked from, a page that changed
after the crawl, or an unknown host are all fail-safe rejections.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scripts.verify_and_label_observations import verify  # noqa: E402

ORG = "923609016"
CAREER_HASH = "c" * 64
ROLE_HASH = "d" * 64


def _profile(pages: list[dict] | None = None, *, status: str = "available") -> dict:
    stored = pages if pages is not None else [
        {
            "url": "https://example.no/karriere/",
            "title": "Karriere",
            "main_text_excerpt": "Vi ansetter folk.",
            "content_sha256": CAREER_HASH,
        }
    ]
    return {
        "organisation_number": ORG,
        "name": "NORDIC EXAMPLE AS",
        "website": "example.no",
        "evidence": {
            "website": {
                "status": status,
                "source_url": "https://example.no/",
                "value": {
                    "final_url": "https://example.no/",
                    "content_sha256": "a" * 64,
                    "identity_assessment": {"status": "exact", "score": 0.95, "publishable": True},
                    "social_links": [],
                    "pages": stored,
                },
            }
        },
    }


def _observation(**proof_overrides) -> dict:
    proof = {
        "type": "linked_from_verified_site",
        "ats": "teamtailor",
        "ats_link_page": "https://example.no/karriere/",
        "ats_link_page_sha256": CAREER_HASH,
        "company_site": "https://example.no/",
    }
    proof.update(proof_overrides)
    return {
        "id": "ats-job-923609016-teamtailor-0001",
        "organisation_number": ORG,
        "platform": "job_board",
        "signal_type": "job_posting",
        "source_url": "https://example.teamtailor.com/jobs/42",
        "retrieved_at": "2026-11-30T10:00:00Z",
        "content_sha256": ROLE_HASH,
        "exact_entity": True,
        "identity_proof": [proof],
        "acquisition_mode": "permitted_public_page",
        "rights_status": "approved",
        "source_class": "job_board",
        "strategy": "ats_role_card",
        "signal": {"title": "Senior konsulent"},
    }


class LinkedFromVerifiedSiteProofTests(unittest.TestCase):
    def test_a_board_linked_from_a_stored_careers_page_is_exact(self) -> None:
        result = verify(_observation(), _profile())
        self.assertEqual(result["exact_entity"], 1)
        self.assertEqual(result["checks"]["linked_site_proof_consistent"], True)

    def test_the_observation_still_needs_a_digest_for_metric_correctness(self) -> None:
        observation = _observation()
        observation["content_sha256"] = ""
        result = verify(observation, _profile())
        self.assertEqual(result["exact_entity"], 1)
        self.assertEqual(result["metric_correct"], 0)

    def test_a_link_page_that_is_not_frozen_evidence_is_rejected(self) -> None:
        result = verify(_observation(), _profile(pages=[]))
        self.assertEqual(result["exact_entity"], 0)

    def test_a_careers_page_that_changed_after_the_crawl_is_rejected(self) -> None:
        result = verify(_observation(ats_link_page_sha256="b" * 64), _profile())
        self.assertEqual(result["exact_entity"], 0)

    def test_a_link_page_on_another_domain_is_rejected(self) -> None:
        result = verify(
            _observation(ats_link_page="https://other.example/karriere/"),
            _profile(),
        )
        self.assertEqual(result["exact_entity"], 0)

    def test_a_company_site_that_is_not_this_profile_is_rejected(self) -> None:
        result = verify(_observation(company_site="https://other.example/"), _profile())
        self.assertEqual(result["exact_entity"], 0)

    def test_an_unknown_board_host_is_rejected(self) -> None:
        observation = _observation()
        observation["source_url"] = "https://jobs.example.com/42"
        result = verify(observation, _profile())
        self.assertEqual(result["exact_entity"], 0)

    def test_a_row_for_another_organisation_is_rejected(self) -> None:
        observation = _observation()
        observation["organisation_number"] = "999999999"
        result = verify(observation, _profile())
        self.assertEqual(result["exact_entity"], 0)

    def test_a_non_exact_company_site_is_rejected(self) -> None:
        profile = _profile()
        profile["evidence"]["website"]["value"]["identity_assessment"] = {
            "status": "related_or_uncertain",
            "score": 0.4,
            "publishable": False,
        }
        result = verify(_observation(), profile)
        self.assertEqual(result["exact_entity"], 0)


if __name__ == "__main__":
    unittest.main()
