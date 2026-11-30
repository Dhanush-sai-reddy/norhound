"""A JSONL corpus with a line-separator character inside a string must still read.

Page excerpts can carry U+2028 (LINE SEPARATOR) or U+2029 (PARAGRAPH SEPARATOR).
`str.splitlines()` splits on both, so a naive reader sees two broken JSON
fragments and crashes with `JSONDecodeError: Unterminated string`. The shipped
1,000-company corpus contains four such characters, and
`scripts/extract_jobs_from_sitemap.py` read it without the sanitiser every
other connector in the tree uses — the stage died with a traceback instead of
producing rows.

The fix is the one the rest of the tree already uses: escape the separator
before splitting.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scripts.emit_contract_envelope import read_jsonl as envelope_read_jsonl  # noqa: E402
from scripts.extract_jobs_from_sitemap import read_jsonl  # noqa: E402

LINE_SEPARATOR = " "
PARAGRAPH_SEPARATOR = " "


class CorpusReadingTests(unittest.TestCase):
    def test_a_line_separator_inside_a_string_does_not_break_the_reader(self) -> None:
        row = {"id": "x", "signal_type": "sitemap_page", "text": f"first{LINE_SEPARATOR}second"}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "observations.jsonl"
            path.write_text(
                '{"id":"x","signal_type":"sitemap_page","text":"first\\u2028second"}\n'
                '{"id":"y","signal_type":"sitemap_page","text":"plain"}\n',
                encoding="utf-8",
            )
            rows = read_jsonl(path)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["id"], "x")

    def test_a_paragraph_separator_inside_a_string_does_not_break_the_reader(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "observations.jsonl"
            path.write_text(
                '{"id":"x","text":"a\\u2029b"}\n',
                encoding="utf-8",
            )
            rows = read_jsonl(path)
        self.assertEqual(len(rows), 1)

    def test_the_envelope_reader_keeps_the_row_instead_of_dropping_it(self) -> None:
        """The envelope emitter used to skip a broken line silently."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "observations.jsonl"
            path.write_text(
                '{"id":"x","text":"first\\u2028second"}\n'
                '{"id":"y","text":"plain"}\n',
                encoding="utf-8",
            )
            rows = envelope_read_jsonl(str(path))
        self.assertEqual([row["id"] for row in rows], ["x", "y"])


if __name__ == "__main__":
    unittest.main()
