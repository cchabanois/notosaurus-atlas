"""Where tools/atlas.py keeps its sources' raw bytes (Sources): a folder given, by name; else the
machine's sources folder, each under a key of what pins it, downloaded once; never a half file.
No network: the downloads are stand-ins counting their calls."""

import io
import json
import sys
import urllib.error
from email.message import Message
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


class _Network:
    """urlopen's stand-in: each call the next of `answers` (bytes answered, or an exception
    raised); the waits asked counted, never waited."""

    def __init__(self, monkeypatch, *answers):
        self.answers, self.calls, self.waits = list(answers), 0, []
        monkeypatch.setattr(atlas.urllib.request, "urlopen", self.urlopen)
        monkeypatch.setattr(atlas.time, "sleep", self.waits.append)

    def urlopen(self, request, timeout=None):
        self.calls += 1
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, BaseException):
            raise answer
        return io.BytesIO(answer)


def _http(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://a/x", code, "error", Message(), None)


def test_an_overpass_answer_cut_short_is_refused_never_kept(monkeypatch, tmp_path):
    """Overpass answers 200 with a "remark" when a query stops halfway (a timeout, out of
    memory), its elements cut short: such an answer was kept as the layer's states. Now asked
    again, then refused; never written to the sources folder."""
    cut = json.dumps({"elements": [{"id": 1}], "remark": "runtime error: Query timed out"}).encode()
    network = _Network(monkeypatch, cut)
    sources = atlas.Sources(tmp_path, keyed=True)
    with pytest.raises(atlas.OverpassError, match="timed out"):
        sources.get("ohm-1914.json", "pin", lambda: atlas.overpass("query"))
    assert network.calls == 4 and network.waits == [30, 60, 120]
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    for bad in (b'{"elements": [{"id": 1}', b'{"version": 0.6}'):
        with pytest.raises(atlas.OverpassError):
            atlas.overpass_checked(bad)
    whole = json.dumps({"elements": [{"id": 1}]}).encode()
    network = _Network(monkeypatch, cut, whole)
    assert sources.get("ohm-1914.json", "pin", lambda: atlas.overpass("query")) == whole
    assert network.calls == 2 and atlas.overpass_checked(whole) == {"elements": [{"id": 1}]}


def test_a_download_is_asked_again_when_the_network_fails(monkeypatch):
    """No connection, a timeout, a server failing (5xx) or busy (429): asked again after a
    wait, a few times, then the failure raised; a 404 at once."""
    network = _Network(monkeypatch, urllib.error.URLError("no route"), TimeoutError(), _http(503), b"data")
    assert atlas.fetch("x.json", None, "https://a/x.json") == b"data"
    assert network.calls == 4 and network.waits == [10, 30, 60]
    network = _Network(monkeypatch, urllib.error.URLError("no route"))
    with pytest.raises(urllib.error.URLError):
        atlas.fetch("x.json", None, "https://a/x.json")
    assert network.calls == 4
    network = _Network(monkeypatch, _http(404))
    with pytest.raises(urllib.error.HTTPError):
        atlas.fetch("x.json", None, "https://a/x.json")
    assert network.calls == 1 and network.waits == []


def test_a_file_written_whole_or_not_at_all(monkeypatch, tmp_path):
    """The files the build writes (a source kept, the lists kept in tools/): aside then renamed;
    a write stopped halfway leaves the file as it was, and no part beside it."""
    path = tmp_path / "kept.json"
    atlas.written(path, b"before")

    def broken(self, data):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_bytes", broken)
    with pytest.raises(OSError):
        atlas.written(path, b"after")
    monkeypatch.undo()
    assert path.read_bytes() == b"before" and [p.name for p in tmp_path.iterdir()] == ["kept.json"]
