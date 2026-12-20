"""The release's safety (tools/release.sh, tools/release_check.py): an archive uploaded is the
checkout's; a release is a draft until its assets are checked, its tag made by its publication."""

import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import atlas_archives  # noqa: E402
import release_check  # noqa: E402


def _archive(path: Path, files: dict[str, str | bytes]) -> Path:
    with tarfile.open(path, mode="w:gz") as tar:
        for name, content in files.items():
            data = content.encode() if isinstance(content, str) else content
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path


def test_an_archive_of_the_checkout_passes(tmp_path):
    for package in (atlas_archives.PRESENT, atlas_archives.PAST):
        archive = _archive(tmp_path / f"{package}.tar.gz", {**atlas_archives.shipped(package), "atlas.cbor": "{}"})
        assert release_check.differences(archive, package) == []


def test_every_file_of_the_code_is_shipped():
    """Each package's .typ files all in its archive (the present's internal.typ imports the
    others: one left out, the package compiles nowhere)."""
    for package in (atlas_archives.PRESENT, atlas_archives.PAST):
        code = {p.name for p in (ROOT / "packages" / package).glob("*.typ")}
        assert code and code <= set(atlas_archives.SHIPPED[package]), code - set(atlas_archives.SHIPPED[package])


def test_an_archive_of_another_commit_is_refused(tmp_path):
    """An archive built before a change of lib.typ (or of the licences, the version): its own
    files said, never uploaded as this commit's."""
    files = atlas_archives.shipped(atlas_archives.PRESENT)
    internal = files["internal.typ"]
    assert isinstance(internal, str)
    old = _archive(tmp_path / "old.tar.gz", files | {"internal.typ": internal + "// older\n"})
    assert release_check.differences(old, atlas_archives.PRESENT) == ["internal.typ: not the checkout's"]
    lacking = _archive(tmp_path / "lacking.tar.gz", {n: c for n, c in files.items() if n != "LICENSE-CLDR"})
    assert release_check.differences(lacking, atlas_archives.PRESENT) == ["LICENSE-CLDR: missing"]
    stray = _archive(tmp_path / "stray.tar.gz", files | {"notes.md": "x"})
    assert release_check.differences(stray, atlas_archives.PRESENT) == ["notes.md: not a file of the package"]


def test_a_release_is_a_draft_until_checked_and_no_tag_is_pushed():
    """release.sh: the draft at the commit checked, its assets downloaded back and compared,
    then published (the tag made then); never a tag pushed by hand before (a release half
    made: a public tag with no assets)."""
    script = (ROOT / "tools" / "release.sh").read_text(encoding="utf-8")
    code = [line.strip() for line in script.splitlines() if line.strip() and not line.strip().startswith("#")]
    assert not any(line.startswith(("git tag", "git push")) for line in code)
    create = next(i for i, line in enumerate(code) if line.startswith("github release create"))
    assert "--draft" in code[create] and '--target "$sha"' in code[create]
    check = next(i for i, line in enumerate(code) if "sha256sum --check" in line)
    publish = next(
        i for i, line in enumerate(code) if line.startswith("github release edit") and "--draft=false" in line
    )
    checked = next(i for i, line in enumerate(code) if line.startswith('"$python" tools/release_check.py'))
    rebuilt_clean = next(i for i, line in enumerate(code) if line.startswith('clean " the build made"'))
    assert rebuilt_clean < checked < create < check < publish
    assert subprocess.run(["sh", "-n", str(ROOT / "tools" / "release.sh")], check=False).returncode == 0
