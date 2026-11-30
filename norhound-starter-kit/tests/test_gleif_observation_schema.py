"""A GLEIF registration row must pass the canonical observation validator.

`scripts/run_gleif_connector.py` emitted `signal_type: "legal_entity_identifier"`
and `platform: "gleif"`. Neither name exists in `PLATFORMS` or `SIGNAL_TYPES`
(`norway_company_agent.external_footprint`), so every GLEIF row failed
`validate_observation` with `['unsupported platform', 'unsupported signal_type']`.
Measured on the shipped 1,000-company corpus: 13 such rows, all unpublished.

A GLEIF LEI record is a legal-entity identifier published by the official GLEIF
API and validated against the Norwegian organisation number, so the row must use
a supported signal type (`company_profile`) and a supported platform
(`company_directory`). The identity proof is unchanged and remains the decisive
part: GLEIF's `validatedAs` value is the organisation number.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from norway_company_agent.external_footprint import publishable_observation, validate_observation  # noqa: E402
from scripts.run_gleif_connector import observation_for  # noqa: E402

ORG = "923609016"

RECORD = {
    "lei": "5493000IBP32UQZ0KL24",
    "legal_name": "NORDIC EXAMPLE AS",
    "entity": {
        "registeredAddress": {
            "country": "NO",
            "addressLines": ["Exampleveien 1"],
            "postalCode": "0150",
            "locality": "OSLO",
        },
        "legalAddress": {
            "country": "NO",
            "addressLines": ["Exampleveien 1"],
            "postalCode": "0150",
            "locality": "OSLO",
        },
        "registeredAs": {
            "value": "RA000472",
            "description": "Brønnøysundregistrene (Enhetsregisteret)",
            "scheme": "RA000472",
        },
        "validatedAs": [
            {
                "value": ORG,
                "description": "Norwegian Organisation Number",
                "scheme": "1988",
            }
        ],
        "registeredAt": "2026-01-01",
    },
}


class GleifSchemaTests(unittest.TestCase):
    def test_a_gleif_row_passes_the_canonical_validator(self) -> None:
        row = observation_for(ORG, RECORD)
        self.assertEqual(validate_observation(row), [])

    def test_the_row_is_publishable(self) -> None:
        self.assertTrue(publishable_observation(observation_for(ORG, RECORD)))

    def test_the_identity_proof_still_states_the_organisation_number(self) -> None:
        row = observation_for(ORG, RECORD)
        proofs = row.get("identity_proof") or []
        types = {str(proof.get("type") or "") for proof in proofs}
        self.assertIn("gleif_registration_validated_as_organisation_number", types)
        values = {
            str(proof.get("value") or "")
            for proof in proofs
            if str(proof.get("type") or "") == "gleif_registration_validated_as_organisation_number"
        }
        self.assertIn(ORG, values)


if __name__ == "__main__":
    unittest.main()
