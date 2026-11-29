"""Where tools/atlas.py keeps its sources' raw bytes (Sources): a folder given, by name; else the
machine's sources folder, each under a key of what pins it, downloaded once; never a half file.
No network: the downloads are stand-ins counting their calls."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas


def test_the_machines_sources_folder_honours_xdg(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert atlas.sources_folder() == tmp_path / "notosaurus-atlas-sources"
    monkeypatch.delenv("XDG_CACHE_HOME")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert atlas.sources_folder() == tmp_path / "home" / ".cache" / "notosaurus-atlas-sources"


def test_where_a_build_keeps_its_sources(monkeypatch, tmp_path):
    """A folder given: its own, each source by its name (as before); none: the machine's,
    keyed; --no-sources-cache: none kept."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    given = atlas.sources_for(tmp_path / "mine")
    assert given.path("x.json", "https://a/v1/x.json") == tmp_path / "mine" / "x.json"
    default = atlas.sources_for(None)
    path = default.path("x.json", "https://a/v1/x.json")
    assert path is not None and path.parent.parent == tmp_path / "notosaurus-atlas-sources" and path.name == "x.json"
    assert atlas.sources_for(None, bypass=True).path("x.json", "https://a/v1/x.json") is None


def test_a_pinned_source_is_downloaded_once(tmp_path):
    """Asked twice at one pin: downloaded once, kept; another pin (a version raised): anew."""
    calls = []

    def download(raw: bytes):
        return lambda: calls.append(raw) or raw

    sources = atlas.Sources(tmp_path, keyed=True)
    assert sources.get("x.json", "https://a/v1/x.json", download(b"one")) == b"one"
    assert sources.get("x.json", "https://a/v1/x.json", download(b"two")) == b"one"
    assert sources.get("x.json", "https://a/v2/x.json", download(b"three")) == b"three"
    assert calls == [b"one", b"three"]
    assert not list(tmp_path.rglob("*.part"))


def test_a_download_stopped_leaves_no_half_file(tmp_path):
    def broken():
        raise OSError("cut")

    sources = atlas.Sources(tmp_path, keyed=True)
    with pytest.raises(OSError):
        sources.get("x.json", "https://a/v1/x.json", broken)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    nothing = atlas.Sources(None)
    calls = []
    for _ in range(2):
        nothing.get("x.json", "pin", lambda: calls.append(1) or b"x")
    assert len(calls) == 2
