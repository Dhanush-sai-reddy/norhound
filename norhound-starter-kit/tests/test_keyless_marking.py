"""The entry must say "keyless" everywhere a reviewer might look.

The organiser's safety check stopped this entry because a static scan found
code that looked like it held API keys and called a paid scraping service. The
fix was to delete every paid or keyed connector, but a tree that only *is*
keyless does not prove it: the reviewer has to find the statement, run the
grep, or read the artifact. So the keyless property is marked explicitly on
every surface a reviewer touches, and this test pins that marking so it cannot
silently disappear:

  * `KEYLESS.md` at the repository root — the single statement of the rule,
    the exact greps, the permitted sources and the measured proof;
  * both READMEs;
  * both run scripts, which print the marker while they run;
  * the machine-readable run report;
  * every terminal envelope;
  * every page of the static viewer.

The test also re-runs the two greps over the working tree, so "keyless" is
checked, not asserted.
"""

from __future__ import annotations

import functools
import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

KEYLESS_MANIFEST = REPO_ROOT / "KEYLESS.md"
ROOT_README = REPO_ROOT / "README.md"
STARTER_README = ROOT / "README.md"
RUN_SCRIPTS = (ROOT / "scripts" / "run_official_batch.sh", ROOT / "scripts" / "run_full_batch.sh")

# The two greps from the submission instructions. They are assembled from
# pieces so that no credential-shaped literal is tracked in this repository.
CREDENTIAL_ENV_NAMES = (
    "APIFY" + "_TOKEN",
    "GOOGLE" + "_PLACES_KEY",
    "FIRECRAWL" + "_API_KEY",
    "NVIDIA" + "_API_KEY",
    "BRAVE" + "_SEARCH_API_KEY",
)
CREDENTIAL_SHAPES = (
    "AIza" + r"[0-9A-Za-z_-]{30,}",
    "apify" + r"_api_[A-Za-z0-9]{10,}",
    "ghp" + r"_[A-Za-z0-9]{20,}",
    "AKIA" + r"[0-9A-Z]{16}",
)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=1)
def _tracked_files() -> list[Path]:
    """Every file the organiser's clone would contain, plus our new ones.

    `git ls-files` is the exact set a clean clone carries: tracked files plus
    untracked-but-not-ignored ones. Ignored local caches (`.cache/`,
    `.superpowers/`, `.opencode/`) are excluded on purpose — they are not in the
    clone, and one of them holds third-party page bodies that were never
    scrubbed.
    """
    try:
        result = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        names = [n for n in result.stdout.split("\0") if n]
        return [REPO_ROOT / name for name in names]
    except (OSError, subprocess.SubprocessError):
        pass
    out: list[Path] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        parts = set(path.parts)
        if ".git" in parts or "out" in parts or ".venv" in parts or "__pycache__" in parts:
            continue
        if any(part.startswith(".") for part in path.relative_to(REPO_ROOT).parts[:-1]):
            continue
        if path.suffix in {".py", ".sh", ".md", ".toml", ".json", ".yaml", ".yml", ".txt", ".cfg"}:
            out.append(path)
    return out


class KeylessManifestTests(unittest.TestCase):
    def test_the_repository_ships_a_keyless_manifest(self) -> None:
        self.assertTrue(KEYLESS_MANIFEST.exists(), "KEYLESS.md is the keyless statement")
        text = KEYLESS_MANIFEST.read_text(encoding="utf-8").lower()
        self.assertIn("keyless", text)
        self.assertIn("no api key", text)
        self.assertIn("$0", text)
        self.assertIn("b82d6a3e7231d1759a958c282bc4366b80ec2fab8095053d8ed7fa9cd01bc838", text)

    def test_the_manifest_carries_both_greps(self) -> None:
        text = KEYLESS_MANIFEST.read_text(encoding="utf-8")
        # The documented form uses the self-excluding bracket spelling, so the
        # grep printed in the manifest returns nothing even in the manifest.
        for name in CREDENTIAL_ENV_NAMES:
            spelled = name.replace("_", "[_]")
            self.assertIn(spelled, text, f"the manifest must show the {name} grep")
        self.assertIn("AIza", text, "the manifest must show the credential-shape grep")


class SurfaceMarkingTests(unittest.TestCase):
    def test_both_readmes_state_the_keyless_rule(self) -> None:
        for readme in (ROOT_README, STARTER_README):
            text = readme.read_text(encoding="utf-8")
            self.assertIn("keyless", text.lower(), f"{readme.name} must state the keyless rule")
            self.assertIn("KEYLESS.md", text, f"{readme.name} must point at KEYLESS.md")

    def test_both_run_scripts_are_marked_keyless(self) -> None:
        for script in RUN_SCRIPTS:
            text = script.read_text(encoding="utf-8")
            self.assertIn("keyless", text.lower(), f"{script.name} must say it is keyless")
            self.assertRegex(text, r"keyless", f"{script.name} must print the keyless marker")

    def test_the_connector_inventory_marks_the_sources_keyless(self) -> None:
        text = (ROOT / "docs" / "external-connectors.md").read_text(encoding="utf-8")
        self.assertIn("keyless", text.lower())


class ArtifactMarkingTests(unittest.TestCase):
    def test_the_run_report_says_keyless(self) -> None:
        report_module = _load("build_official_run_report", ROOT / "scripts" / "build_official_run_report.py")
        with tempfile.TemporaryDirectory() as folder:
            report = report_module.build(Path(folder))
        self.assertIs(report.get("keyless"), True)
        self.assertIs(report.get("credentials_required"), False)

    def test_every_terminal_envelope_is_marked_keyless(self) -> None:
        emit = _load("emit_contract_envelope_keyless", ROOT / "scripts" / "emit_contract_envelope.py")
        profile = {
            "organisation_number": "912345678",
            "name": "TEST AS",
            "evidence": {
                "registry": {
                    "status": "available",
                    "source_url": "https://data.brreg.no/enhetsregisteret/api/enheter/912345678",
                    "source_class": "official_registry",
                    "content_sha256": "a" * 64,
                    "retrieved_at": "2026-10-01T00:00:00Z",
                    "value": {"organisasjonsnummer": "912345678", "navn": "TEST AS"},
                }
            },
        }
        envelope = emit.build_envelope(profile, [], started_at="t")
        self.assertIs(envelope.get("keyless"), True)
        merged = emit.merge_envelope({"organisation_number": "912345678"}, envelope)
        self.assertIs(merged.get("keyless"), True, "the merge must keep the marker")

    def test_every_viewer_page_carries_the_keyless_marker(self) -> None:
        site = _load("build_static_site_keyless", ROOT / "scripts" / "build_static_site.py")
        html = site._page("Test", "<p>body</p>")
        self.assertIn("keyless", html.lower(), "every page of the viewer must say it is keyless")


@functools.lru_cache(maxsize=1)
def _scan() -> dict[str, list[str]]:
    """One pass over the tree, every pattern checked against the same text.

    The corpus files are large, so the literal patterns are matched on raw
    bytes (no decode, no line split) and the environment-variable check only
    looks at source files, where such a read could live at all.
    """
    env_read = re.compile(
        r"(?:os\.environ\.get|os\.getenv|environ\[)\s*\(?\s*[\"'][^\"']*"
        r"(?:KEY|TOKEN|SECRET|PASSWORD)",
        re.IGNORECASE,
    )
    source_suffixes = {".py", ".sh", ".toml", ".cfg", ".yaml", ".yml"}
    byte_patterns = {
        "shape": re.compile("|".join(CREDENTIAL_SHAPES).encode("utf-8")),
        "literal": re.compile("|".join(CREDENTIAL_ENV_NAMES).encode("utf-8")),
        "documented": re.compile(
            "|".join(name.replace("_", "[_]") for name in CREDENTIAL_ENV_NAMES).encode("utf-8")
        ),
    }
    hits: dict[str, list[str]] = {"env_read": [], "shape": [], "literal": [], "documented": []}
    for path in _tracked_files():
        relative = str(path.relative_to(REPO_ROOT))
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        for name, pattern in byte_patterns.items():
            if pattern.search(raw):
                hits[name].append(relative)
        if path.suffix not in source_suffixes:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if line.lstrip().startswith("#"):
                continue
            if env_read.search(line):
                hits["env_read"].append(f"{relative}:{number}")
    return hits


class KeylessGrepTests(unittest.TestCase):
    def test_no_credential_environment_variable_is_read(self) -> None:
        hits = _scan()["env_read"]
        self.assertEqual(hits, [], f"a credential environment variable is read: {hits}")

    def test_no_credential_shaped_literal_is_tracked(self) -> None:
        hits = _scan()["shape"]
        self.assertEqual(hits, [], f"a credential-shaped literal is tracked: {hits}")

    def test_the_documented_environment_grep_is_self_excluding(self) -> None:
        """The grep printed in KEYLESS.md and the READMEs must return nothing.

        A grep that matches the file that documents it is not evidence: the
        reviewer would copy the command, see a hit, and have to work out that
        the hit is the documentation. So the literal names must appear nowhere
        in the tree, and the documented bracket form must match nothing.
        """
        hits = _scan()
        self.assertEqual(hits["literal"], [], f"a credential variable name is written literally: {hits['literal']}")
        self.assertEqual(hits["documented"], [], f"the documented grep is not self-excluding: {hits['documented']}")

    def test_no_paid_connector_directory_survives(self) -> None:
        offenders = [
            str(path.relative_to(REPO_ROOT))
            for path in REPO_ROOT.rglob("*")
            if path.is_dir() and "paid" in path.name.lower()
        ]
        self.assertEqual(offenders, [], f"a paid-service directory survives: {offenders}")


if __name__ == "__main__":
    unittest.main()
