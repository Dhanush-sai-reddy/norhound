"""A frozen official input must never be trusted because it is non-empty.

The clean-machine proof died on the way in: `curl` was writing straight into
the cache path, the connection dropped mid-transfer, and the run was left with
a truncated archive that the `-s` (non-empty) reuse check accepted. The next
run would have used that archive as if it were the official one.

The fetcher therefore does three things the old `curl -o` did not:

  * it downloads to a temporary file and only moves the file into the cache
    after the archive has been validated,
  * it validates the archive (a gzip stream must decompress to the end), and
  * it pins the *decompressed* content hash of the company universe, so a
    changed or truncated archive is caught and the operator is told.

The content hash is of the decompressed bytes, not of the compressed file:
re-gzipping the same content with a different compression level changes the
bytes on the wire but not the data, and the data is what the batch is built
from.
"""

from __future__ import annotations

import gzip
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scripts.fetch_frozen_inputs import (  # noqa: E402
    BRREG_URL,
    UNIVERSE_CONTENT_SHA256,
    UNIVERSE_URL,
    FrozenInputError,
    ensure_input,
)
from scripts import fetch_frozen_inputs  # noqa: E402

PAYLOAD = b'{"organisation_number":"810034882","name":"SANDNES ELEKTRISKE AS"}\n'


def _archive(payload: bytes = PAYLOAD) -> bytes:
    # mtime=0 keeps the bytes deterministic: gzip.compress otherwise stamps
    # the current time into the header, so two archives of the same payload
    # differ.
    return gzip.compress(payload, mtime=0)


def _content_sha256(payload: bytes = PAYLOAD) -> str:
    return hashlib.sha256(payload).hexdigest()


class _Fetcher:
    """A stand-in for the network: it returns the chunks it was given."""

    def __init__(self, *attempts: list[bytes] | Exception) -> None:
        self.attempts = list(attempts)
        self.calls = 0

    def __call__(self, url: str, timeout: float):  # noqa: ANN001, ANN201
        self.calls += 1
        if not self.attempts:
            raise AssertionError("the network was used unexpectedly")
        nxt = self.attempts.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return iter(nxt)


class FetchFrozenInputsTests(unittest.TestCase):
    def test_a_valid_archive_is_downloaded_and_kept(self) -> None:
        with self.subTest("the cache ends up holding the archive"):
            import tempfile

            with tempfile.TemporaryDirectory() as folder:
                dest = Path(folder) / "universe.jsonl.gz"
                fetcher = _Fetcher([_archive()])
                result = ensure_input(
                    UNIVERSE_URL,
                    dest,
                    expected_content_sha256=_content_sha256(),
                    fetch=fetcher,
                )
                self.assertTrue(dest.exists())
                self.assertEqual(dest.read_bytes(), _archive())
                self.assertEqual(result["status"], "downloaded")
                self.assertEqual(result["content_sha256"], _content_sha256())

    def test_a_truncated_archive_is_never_left_in_the_cache(self) -> None:
        """The failure that stopped the clean-machine proof."""
        import tempfile

        truncated = _archive()[: len(_archive()) // 2]
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "brreg.json.gz"
            fetcher = _Fetcher([truncated])
            with self.assertRaises(FrozenInputError):
                ensure_input(BRREG_URL, dest, fetch=fetcher, attempts=1)
            self.assertFalse(dest.exists(), "a broken archive must not reach the cache")
            self.assertEqual(list(Path(folder).iterdir()), [], "no temporary file may be left behind")

    def test_a_truncated_transfer_is_retried(self) -> None:
        """A dropped connection is a transport failure, not a data change."""
        import tempfile

        truncated = _archive()[: len(_archive()) // 2]
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "brreg.json.gz"
            fetcher = _Fetcher([truncated], [_archive()])
            result = ensure_input(BRREG_URL, dest, fetch=fetcher, attempts=2)
            self.assertEqual(result["status"], "downloaded")
            self.assertEqual(result["attempts"], 2)
            self.assertEqual(dest.read_bytes(), _archive())

    def test_a_corrupt_cached_file_is_replaced(self) -> None:
        """A non-empty cache file is not proof that the cache file is good."""
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "brreg.json.gz"
            dest.write_bytes(_archive()[:10])
            fetcher = _Fetcher([_archive()])
            result = ensure_input(BRREG_URL, dest, fetch=fetcher)
            self.assertEqual(result["status"], "downloaded")
            self.assertEqual(dest.read_bytes(), _archive())

    def test_a_good_cached_file_is_reused_without_touching_the_network(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "universe.jsonl.gz"
            dest.write_bytes(_archive())
            fetcher = _Fetcher()  # raises if it is called
            result = ensure_input(
                UNIVERSE_URL,
                dest,
                expected_content_sha256=_content_sha256(),
                fetch=fetcher,
            )
            self.assertEqual(result["status"], "reused")
            self.assertEqual(fetcher.calls, 0)

    def test_an_archive_whose_content_differs_from_the_pin_is_rejected(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "universe.jsonl.gz"
            fetcher = _Fetcher([_archive(b'{"organisation_number":"1"}\n')])
            with self.assertRaises(FrozenInputError) as caught:
                ensure_input(
                    UNIVERSE_URL,
                    dest,
                    expected_content_sha256=_content_sha256(),
                    fetch=fetcher,
                )
            self.assertIn("content hash", str(caught.exception))
            self.assertFalse(dest.exists())

    def test_a_failed_transfer_is_retried(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "brreg.json.gz"
            fetcher = _Fetcher(OSError("connection reset"), [_archive()])
            result = ensure_input(BRREG_URL, dest, fetch=fetcher)
            self.assertEqual(result["status"], "downloaded")
            self.assertEqual(result["attempts"], 2)
            self.assertEqual(fetcher.calls, 2)

    def test_the_company_universe_is_pinned_to_its_published_content(self) -> None:
        """The pin is what makes the batch reproducible."""
        self.assertEqual(
            UNIVERSE_CONTENT_SHA256,
            "b82d6a3e7231d1759a958c282bc4366b80ec2fab8095053d8ed7fa9cd01bc838",
        )

    def test_the_inputs_are_keyless_public_downloads(self) -> None:
        self.assertTrue(UNIVERSE_URL.startswith("https://builderr.ai/"))
        self.assertTrue(BRREG_URL.startswith("https://data.brreg.no/"))


class _FakeResponse:
    """The parts of an HTTP response the resumable downloader uses."""

    def __init__(self, body: bytes, *, status: int = 200, headers: dict | None = None) -> None:
        self._body = body
        self.status = status
        self.headers = headers or {"Content-Length": str(len(body))}

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            body, self._body = self._body, b""
            return body
        body, self._body = self._body[:size], self._body[size:]
        return body

    def getcode(self) -> int:
        return self.status

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


class ResumableDownloadTests(unittest.TestCase):
    """The register snapshot is 205 MB; a dropped connection must not lose it.

    The clean-machine proof of 30 Nov 2026 failed exactly here: the transfer
    ended early, the archive was not a complete gzip stream, and the run died
    before it started. The downloader now keeps the partial file and asks for
    the rest with a Range request.
    """

    def _patch_urlopen(self, handler) -> None:  # noqa: ANN001
        self._original = fetch_frozen_inputs.urllib.request.urlopen
        fetch_frozen_inputs.urllib.request.urlopen = handler  # type: ignore[assignment]
        self.addCleanup(
            lambda: setattr(fetch_frozen_inputs.urllib.request, "urlopen", self._original)
        )

    def test_a_dropped_transfer_continues_from_the_bytes_already_on_disk(self) -> None:
        import tempfile

        body = _archive()
        seen_ranges: list[str | None] = []

        def handler(request, timeout=None):  # noqa: ANN001, ANN202
            start = 0
            range_header = request.headers.get("Range") if hasattr(request, "headers") else None
            seen_ranges.append(range_header)
            if range_header:
                start = int(range_header.split("=")[1].split("-")[0])
                return _FakeResponse(
                    body[start:],
                    status=206,
                    headers={"Content-Length": str(len(body) - start)},
                )
            # The first response is cut short after half the file.
            half = len(body) // 2
            return _FakeResponse(
                body[:half],
                status=200,
                headers={"Content-Length": str(len(body))},
            )

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "brreg.json.gz"
            self._patch_urlopen(handler)
            first = fetch_frozen_inputs._stream_to_file(BRREG_URL, dest, 30.0, 0)
            self.assertFalse(first, "a short transfer must be reported as incomplete")
            self.assertEqual(dest.stat().st_size, len(body) // 2)

            second = fetch_frozen_inputs._stream_to_file(
                BRREG_URL, dest, 30.0, dest.stat().st_size
            )
            self.assertTrue(second)
            self.assertEqual(dest.read_bytes(), body)
            self.assertIsNotNone(seen_ranges[1], "the second attempt must ask for the rest")
            self.assertIn("bytes=", seen_ranges[1])

    def test_a_server_that_ignores_the_range_request_restarts_the_file(self) -> None:
        """Appending to a body that starts at byte 0 would corrupt the file."""
        import tempfile

        body = _archive()

        def handler(request, timeout=None):  # noqa: ANN001, ANN202
            return _FakeResponse(body, status=200, headers={"Content-Length": str(len(body))})

        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "brreg.json.gz"
            dest.write_bytes(body[:5])
            self._patch_urlopen(handler)
            fetch_frozen_inputs._stream_to_file(BRREG_URL, dest, 30.0, dest.stat().st_size)
            self.assertEqual(dest.read_bytes(), body, "the file must be rewritten, not appended to")


if __name__ == "__main__":
    unittest.main()
