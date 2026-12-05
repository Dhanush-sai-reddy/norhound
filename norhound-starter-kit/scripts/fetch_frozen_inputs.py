"""Fetch the frozen official inputs and prove they are the ones we shipped.

The two official inputs are public downloads: the Builderr company universe and
the Brønnøysund register snapshot. Both are gzip archives, and both used to be
fetched with `curl -o <cache path>`, which is unsafe in two ways:

  * a connection that dies mid-transfer leaves a truncated archive at the cache
    path, and
  * the reuse check was `-s` (non-empty), so the next run accepted that
    truncated archive as the official one.

This module downloads to a temporary file, validates the archive, and only
then moves it into the cache. The company universe is additionally pinned to
the SHA-256 of its *decompressed* content, so the batch is built from the same
data every time. The content hash is used rather than the hash of the
compressed file because re-gzipping the same data with another compression
level changes the bytes on the wire but not the data.

The register snapshot is a rolling live download with no published hash, so it
is checked for integrity only.

No credential is read and no paid service is used: both files are public.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Iterable, Iterator

UNIVERSE_URL = "https://builderr.ai/signalpost-company-universe-2025.jsonl.gz"
BRREG_URL = "https://data.brreg.no/enhetsregisteret/api/enheter/lastned"

# SHA-256 of the decompressed company universe (411,160 organisations) that the
# submission was built against.
UNIVERSE_CONTENT_SHA256 = "b82d6a3e7231d1759a958c282bc4366b80ec2fab8095053d8ed7fa9cd01bc838"

USER_AGENT = "NorHound/1.0 (+https://github.com/Dhanush-sai-reddy/norhound)"
CHUNK_SIZE = 1 << 20


class FrozenInputError(RuntimeError):
    """A frozen official input could not be fetched or could not be verified."""


def _http_fetch(url: str, timeout: float) -> Iterator[bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        while True:
            chunk = response.read(CHUNK_SIZE)
            if not chunk:
                break
            yield chunk


def _stream_to_file(url: str, dest: Path, timeout: float, start: int = 0) -> bool:
    """Append the body of `url` to `dest`, resuming with a Range request.

    The register snapshot is a 205 MB rolling download; a connection that dies
    half way through used to throw the whole file away and start again, which
    on a slow or flaky link means the run never gets the file. With `start`
    bytes already on disk the server is asked for the rest
    (`Range: bytes=<start>-`), and the partial file is kept between attempts.

    Returns True when the server says the transfer is complete (it sent a
    Content-Length and we read exactly that many bytes), False when the
    transfer ended early. A server that ignores the Range request and answers
    200 is handled by restarting the file from zero.
    """
    headers = {"User-Agent": USER_AGENT}
    if start:
        headers["Range"] = f"bytes={start}-"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        status = getattr(response, "status", None) or response.getcode()
        if start and status != 206:
            # The server ignored the range request: the body starts at byte 0,
            # so the partial file has to be thrown away rather than appended to.
            start = 0
            mode = "wb"
        else:
            mode = "ab" if start else "wb"
        length_header = response.headers.get("Content-Length")
        expected = (start + int(length_header)) if length_header else None
        written = start
        with dest.open(mode) as handle:
            while True:
                chunk = response.read(CHUNK_SIZE)
                if not chunk:
                    break
                handle.write(chunk)
                written += len(chunk)
        if expected is None:
            return True
        return written >= expected


def archive_digest(path: Path) -> tuple[str, int]:
    """Return ``(sha256 of the decompressed content, decompressed byte count)``.

    A truncated archive raises `FrozenInputError`: the gzip stream ends before
    its end-of-stream marker.
    """
    digest = hashlib.sha256()
    size = 0
    try:
        with gzip.open(path, "rb") as handle:
            while True:
                chunk = handle.read(CHUNK_SIZE)
                if not chunk:
                    break
                digest.update(chunk)
                size += len(chunk)
    except (OSError, EOFError) as exc:
        raise FrozenInputError(f"{path.name} is not a complete gzip archive: {exc}") from exc
    return digest.hexdigest(), size


def _write_to_temp(url: str, temp: Path, fetch: Callable[[str, float], Iterable[bytes]], timeout: float) -> None:
    temp.unlink(missing_ok=True)
    with temp.open("wb") as handle:
        for chunk in fetch(url, timeout):
            handle.write(chunk)


def ensure_input(
    url: str,
    dest: Path,
    *,
    expected_content_sha256: str | None = None,
    attempts: int = 5,
    timeout: float = 120.0,
    fetch: Callable[[str, float], Iterable[bytes]] | None = None,
) -> dict:
    """Make sure `dest` holds a verified copy of `url`.

    A cached file is reused only when it is a complete archive and, when a pin
    is given, when its content matches that pin. Otherwise it is replaced.

    The download is resumable: a transfer that dies half way through keeps its
    partial file and continues with a Range request on the next attempt, so a
    flaky connection to a 205 MB file costs a retry instead of the whole run.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists():
        try:
            content_sha256, content_bytes = archive_digest(dest)
        except FrozenInputError:
            content_sha256, content_bytes = None, 0
        if content_sha256 is not None and (
            expected_content_sha256 is None or content_sha256 == expected_content_sha256
        ):
            return {
                "url": url,
                "path": str(dest),
                "status": "reused",
                "attempts": 0,
                "file_bytes": dest.stat().st_size,
                "content_bytes": content_bytes,
                "content_sha256": content_sha256,
                "expected_content_sha256": expected_content_sha256,
                "gzip_valid": True,
            }
        # The cached copy is broken or no longer the pinned archive.
        dest.unlink(missing_ok=True)

    temp = dest.with_name(dest.name + ".part")
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            if fetch is None:
                # Real download: resumable, and the partial file survives a
                # failed attempt.
                start = temp.stat().st_size if temp.exists() else 0
                complete = _stream_to_file(url, temp, timeout, start)
                if not complete:
                    raise FrozenInputError("the transfer ended before the announced length")
            else:
                # Injected fetcher (tests): write the whole body in one go.
                _write_to_temp(url, temp, fetch, timeout)
            content_sha256, content_bytes = archive_digest(temp)
        except (OSError, EOFError, urllib.error.URLError, FrozenInputError) as exc:
            last_error = exc
            if attempt < attempts:
                # Keep the partial file: the next attempt resumes it.
                if fetch is not None:
                    temp.unlink(missing_ok=True)
                time.sleep(0.5 * (2 ** (attempt - 1)))
                continue
            temp.unlink(missing_ok=True)
            raise FrozenInputError(f"could not download {url}: {exc}") from exc

        if expected_content_sha256 and content_sha256 != expected_content_sha256:
            temp.unlink(missing_ok=True)
            raise FrozenInputError(
                f"{url} content hash {content_sha256} does not match the pinned hash "
                f"{expected_content_sha256}; the archive is intact but the data changed. "
                "Check the change, then update UNIVERSE_CONTENT_SHA256 in "
                "scripts/fetch_frozen_inputs.py."
            )

        os.replace(temp, dest)
        return {
            "url": url,
            "path": str(dest),
            "status": "downloaded",
            "attempts": attempt,
            "file_bytes": dest.stat().st_size,
            "content_bytes": content_bytes,
            "content_sha256": content_sha256,
            "expected_content_sha256": expected_content_sha256,
            "gzip_valid": True,
        }

    raise FrozenInputError(f"could not download {url}: {last_error}")


def fetch_universe(dest: Path, **kwargs) -> dict:  # noqa: ANN003
    return ensure_input(
        UNIVERSE_URL,
        dest,
        expected_content_sha256=UNIVERSE_CONTENT_SHA256,
        **kwargs,
    )


def fetch_register(dest: Path, **kwargs) -> dict:  # noqa: ANN003
    """The register snapshot is a rolling download: integrity only, no pin."""
    return ensure_input(BRREG_URL, dest, **kwargs)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download and verify the frozen official inputs (keyless, public)."
    )
    parser.add_argument("--universe", type=Path, required=True, help="Path of the company universe archive")
    parser.add_argument("--brreg", type=Path, required=True, help="Path of the register snapshot archive")
    parser.add_argument("--report", type=Path, default=None, help="Where to write the JSON report")
    parser.add_argument("--attempts", type=int, default=5, help="Downloads to try per input (each one resumes the partial file)")
    parser.add_argument("--timeout", type=float, default=120.0, help="Socket timeout per read, in seconds")
    args = parser.parse_args()

    report: dict = {"inputs": []}
    try:
        report["inputs"].append(
            fetch_universe(args.universe, attempts=args.attempts, timeout=args.timeout)
        )
        report["inputs"].append(
            fetch_register(args.brreg, attempts=args.attempts, timeout=args.timeout)
        )
    except FrozenInputError as exc:
        report["error"] = str(exc)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"official input failed: {exc}", file=sys.stderr)
        return 1

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    for entry in report["inputs"]:
        print(
            f"{Path(entry['path']).name}: {entry['status']} "
            f"({entry['file_bytes']} bytes, content sha256 {entry['content_sha256']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
