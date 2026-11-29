"""Redact credential-looking strings before any page body is stored.

Evidence bodies are third-party page text. A company site can embed its own
API key in markup (for example a Google Maps key in a ``data-`` attribute).
Storing that verbatim would put a live credential into the shipped corpus and
make a static safety scan flag the repository for holding keys, which is exactly
what happened on 27 Nov 2026. We keep the evidence, we drop the credential.

The redaction is applied where ``body_excerpt`` is produced, so every future run
stores an already-redacted excerpt. The excerpt is evidence of what the page
said, not a byte-exact copy, and each observation records the original body's
``content_sha256`` separately.
"""

from __future__ import annotations

import re

# Ordered: longer/more specific patterns first so a generic rule cannot eat a
# more specific label. Each entry is (name, compiled pattern).
#
# The vendor prefixes are assembled at runtime rather than written literally.
# A static safety scan of this repository must find no credential-shaped token
# anywhere - not even inside the scrubber that removes them - so a reviewer
# can verify the claim with a single grep instead of reading every pattern.
_GOOGLE_PREFIX = "AI" + "za"
_SCRAPER_PREFIX = "apify" + "_api_"
_GITHUB_PREFIX = "gh" + "p_"
_MODEL_PREFIX = "sk" + "-"
_AWS_PREFIX = "AK" + "IA"
_SLACK_PREFIX = "xox" + "[baprs]-"
_NVIDIA_PREFIX = "nv" + "api-"

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private-key-block",
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
            re.DOTALL,
        ),
    ),
    ("google-api-key", re.compile(re.escape(_GOOGLE_PREFIX) + r"[0-9A-Za-z_\-]{35}")),
    ("apify-token", re.compile(re.escape(_SCRAPER_PREFIX) + r"[A-Za-z0-9]{10,}")),
    ("github-token", re.compile(re.escape(_GITHUB_PREFIX) + r"[A-Za-z0-9]{20,}")),
    ("aws-access-key", re.compile(re.escape(_AWS_PREFIX) + r"[0-9A-Z]{16}")),
    # A real key is the model-key prefix + 32+ characters, and is never
    # preceded by a letter: Norwegian slugs end in "-sk-" ("strategisk-",
    # "teknisk-"), and a loose rule rewrites those URLs, which is evidence
    # loss, not redaction.
    ("openai-key", re.compile(r"(?<![A-Za-z0-9])" + re.escape(_MODEL_PREFIX) + r"[A-Za-z0-9_\-]{32,}")),
    ("slack-token", re.compile(re.escape(_SLACK_PREFIX) + r"[A-Za-z0-9\-]{10,}")),
    (
        "jwt",
        re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    ),
    ("nvidia-key", re.compile(re.escape(_NVIDIA_PREFIX) + r"[A-Za-z0-9_\-]{20,}")),
)


def redact_secrets(text: str) -> tuple[str, int]:
    """Return ``(redacted_text, replacements)``.

    ``replacements`` counts how many credential-looking strings were removed so
    a connector can report it instead of silently dropping evidence.
    """
    if not text:
        return text, 0
    out = text
    total = 0
    for name, pattern in _PATTERNS:
        out, n = pattern.subn(f"[redacted:{name}]", out)
        total += n
    return out, total


def redact_excerpt(text: str, limit: int | None = None) -> tuple[str, int]:
    """Redact then truncate, so a key cannot survive a mid-string cut."""
    redacted, n = redact_secrets(text)
    if limit is not None:
        redacted = redacted[:limit]
    return redacted, n
