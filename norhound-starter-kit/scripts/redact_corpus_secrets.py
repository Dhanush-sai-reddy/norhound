#!/usr/bin/env python3
"""Redact credential-looking strings from an already-built corpus file.

A company site can embed its own API key in markup (nikkelverk.no shipped a
Google Maps key in a ``data-`` attribute), and a stored ``body_excerpt`` copies
it verbatim into the corpus. A static safety scan then reads the repository as
holding keys. This rewrites a JSONL corpus in place, redacting those strings
wherever they appear, and reports how many it removed.

Only the excerpt text changes; the observation's ``content_sha256`` still
records the hash of the original body, and no claim, date or identity proof is
touched.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from norway_company_agent.redaction import redact_secrets  # noqa: E402


def scrub_value(value):
    """Recursively redact every string in a JSON value; return (value, count)."""
    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, list):
        total = 0
        out = []
        for item in value:
            new, n = scrub_value(item)
            out.append(new)
            total += n
        return out, total
    if isinstance(value, dict):
        total = 0
        out = {}
        for key, item in value.items():
            new, n = scrub_value(item)
            out[key] = new
            total += n
        return out, total
    return value, 0


def scrub_file(path: Path, output: Path | None = None) -> dict:
    rows = 0
    changed = 0
    replacements = 0
    out_lines: list[str] = []
    # Split on "\n" only: a stored excerpt can contain a raw U+2028/U+2029,
    # which str.splitlines() treats as a line break and would corrupt the row.
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line.strip():
            continue
        rows += 1
        row = json.loads(line)
        new, n = scrub_value(row)
        if n:
            changed += 1
            replacements += n
        out_lines.append(json.dumps(new, ensure_ascii=False))
    target = output or path
    target.write_text("".join(line + "\n" for line in out_lines), encoding="utf-8")
    return {
        "file": str(path),
        "rows": rows,
        "rows_changed": changed,
        "replacements": replacements,
        "output": str(target),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Redact credentials from a stored corpus.")
    parser.add_argument("--input", required=True, nargs="+", help="JSONL file(s) to scrub in place")
    parser.add_argument("--report", default=None, help="Write a JSON report here")
    args = parser.parse_args()

    reports = [scrub_file(Path(p)) for p in args.input]
    payload = {
        "files": reports,
        "rows": sum(r["rows"] for r in reports),
        "rows_changed": sum(r["rows_changed"] for r in reports),
        "replacements": sum(r["replacements"] for r in reports),
        "note": "Only excerpt text changed; content_sha256 still records the original body.",
    }
    if args.report:
        Path(args.report).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
