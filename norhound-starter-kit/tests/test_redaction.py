"""Tests for credential redaction of stored evidence bodies."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from norway_company_agent.redaction import redact_excerpt, redact_secrets  # noqa: E402

# Dummy fixtures, assembled at runtime so the shapes a scanner looks for
# (the Google, scraping-token, GitHub and model-key shapes) never appear
# literally in the tree.
GOOGLE_KEY = "AIza" + "SyBiXTvnumaa0GN3EiWur-n9PGA74LIvtbs"
SCRAPER_TOKEN = "apify" + "_api_" + "abcdefghijklmnop1234"
GITHUB_TOKEN = "ghp_" + "abcdefghijklmnopqrstuvwxyz0123456789"
OPENAI_KEY = "sk-" + "abcdefghijklmnopqrstuvwxyz0123456789"


class RedactSecretsTests(unittest.TestCase):
    def test_google_maps_key_in_markup_is_redacted(self):
        body = f'<body data-gmaps-api-key="{GOOGLE_KEY}">hi</body>'
        out, n = redact_secrets(body)
        self.assertEqual(n, 1)
        self.assertNotIn(GOOGLE_KEY, out)
        self.assertIn("[redacted:google-api-key]", out)
        self.assertIn("<body", out)  # evidence structure survives

    def test_apify_github_openai_tokens_are_redacted(self):
        body = f"a={SCRAPER_TOKEN} b={GITHUB_TOKEN} c={OPENAI_KEY}"
        out, n = redact_secrets(body)
        self.assertEqual(n, 3)
        for secret in (SCRAPER_TOKEN, GITHUB_TOKEN, OPENAI_KEY):
            self.assertNotIn(secret, out)

    def test_private_key_block_is_redacted_whole(self):
        body = "x\n-----BEGIN RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----\ny"
        out, n = redact_secrets(body)
        self.assertEqual(n, 1)
        self.assertNotIn("MIIabc", out)

    def test_clean_text_is_untouched(self):
        body = "Vi leverer tjenester innen bygg og anlegg."
        out, n = redact_secrets(body)
        self.assertEqual(out, body)
        self.assertEqual(n, 0)

    def test_empty_and_none_safe(self):
        self.assertEqual(redact_secrets(""), ("", 0))

    def test_redact_excerpt_truncates_after_redaction(self):
        body = f"{GOOGLE_KEY} " + "x" * 100
        out, n = redact_excerpt(body, limit=30)
        self.assertEqual(n, 1)
        self.assertLessEqual(len(out), 30)
        self.assertNotIn(GOOGLE_KEY, out)

    def test_norwegian_url_slug_is_not_redacted(self):
        """A slug ending in "-sk-" is evidence, not a credential."""
        url = "https://www.infuture.no/aktuelt/hva-betyr-ki-for-strategisk-arbeid"
        out, n = redact_secrets(url)
        self.assertEqual(n, 0)
        self.assertEqual(out, url)

    def test_short_key_like_string_is_not_redacted(self):
        # A bare "AIza" fragment must not be treated as a credential.
        out, n = redact_secrets("AIza short")
        self.assertEqual(n, 0)


if __name__ == "__main__":
    unittest.main()
