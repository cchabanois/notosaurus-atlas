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
import atlas_download
import atlas_past


def test_the_machines_sources_folder_honours_xdg(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert atlas_download.sources_folder() == tmp_path / "notosaurus-atlas-sources"
    monkeypatch.delenv("XDG_CACHE_HOME")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert atlas_download.sources_folder() == tmp_path / "home" / ".cache" / "notosaurus-atlas-sources"


def test_where_a_build_keeps_its_sources(monkeypatch, tmp_path):
    """A folder given: its own, each source by its name (as before); none: the machine's,
    keyed; --no-sources-cache: none kept."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    given = atlas_download.sources_for(tmp_path / "mine")
    assert given.path("x.json", "https://a/v1/x.json") == tmp_path / "mine" / "x.json"
    default = atlas_download.sources_for(None)
    path = default.path("x.json", "https://a/v1/x.json")
    assert path is not None and path.parent.parent == tmp_path / "notosaurus-atlas-sources" and path.name == "x.json"
    assert atlas_download.sources_for(None, bypass=True).path("x.json", "https://a/v1/x.json") is None


def test_a_pinned_source_is_downloaded_once(tmp_path):
    """Asked twice at one pin: downloaded once, kept; another pin (a version raised): anew."""
    calls = []

    def download(raw: bytes):
        return lambda: calls.append(raw) or raw

    sources = atlas_download.Sources(tmp_path, keyed=True)
    assert sources.get("x.json", "https://a/v1/x.json", download(b"one")) == b"one"
    assert sources.get("x.json", "https://a/v1/x.json", download(b"two")) == b"one"
    assert sources.get("x.json", "https://a/v2/x.json", download(b"three")) == b"three"
    assert calls == [b"one", b"three"]
    assert not list(tmp_path.rglob("*.part"))


def test_a_download_stopped_leaves_no_half_file(tmp_path):
    def broken():
        raise OSError("cut")

    sources = atlas_download.Sources(tmp_path, keyed=True)
    with pytest.raises(OSError):
        sources.get("x.json", "https://a/v1/x.json", broken)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    nothing = atlas_download.Sources(None)
    calls = []
    for _ in range(2):
        nothing.get("x.json", "pin", lambda: calls.append(1) or b"x")
    assert len(calls) == 2


class _Network:
    """urlopen's stand-in: each call the next of `answers` (bytes answered, or an exception
    raised); the waits asked counted, never waited."""

    def __init__(self, monkeypatch, *answers):
        self.answers, self.calls, self.waits = list(answers), 0, []
        monkeypatch.setattr(atlas_download.urllib.request, "urlopen", self.urlopen)
        monkeypatch.setattr(atlas_download.time, "sleep", self.waits.append)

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
    sources = atlas_download.Sources(tmp_path, keyed=True)
    with pytest.raises(atlas_past.OverpassError, match="timed out"):
        sources.get("ohm-1914.json", "pin", lambda: atlas_past.overpass("query"))
    assert network.calls == 4 and network.waits == [30, 60, 120]
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]
    for bad in (b'{"elements": [{"id": 1}', b'{"version": 0.6}'):
        with pytest.raises(atlas_past.OverpassError):
            atlas_past.overpass_checked(bad)
    whole = json.dumps({"elements": [{"id": 1}]}).encode()
    network = _Network(monkeypatch, cut, whole)
    assert sources.get("ohm-1914.json", "pin", lambda: atlas_past.overpass("query")) == whole
    assert network.calls == 2 and atlas_past.overpass_checked(whole) == {"elements": [{"id": 1}]}


def test_a_download_is_asked_again_when_the_network_fails(monkeypatch):
    """No connection, a timeout, a server failing (5xx) or busy (429): asked again after a
    wait, a few times, then the failure raised; a 404 at once."""
    network = _Network(monkeypatch, urllib.error.URLError("no route"), TimeoutError(), _http(503), b"data")
    assert atlas_download.fetch("x.json", None, "https://a/x.json") == b"data"
    assert network.calls == 4 and network.waits == [10, 30, 60]
    network = _Network(monkeypatch, urllib.error.URLError("no route"))
    with pytest.raises(urllib.error.URLError):
        atlas_download.fetch("x.json", None, "https://a/x.json")
    assert network.calls == 4
    network = _Network(monkeypatch, _http(404))
    with pytest.raises(urllib.error.HTTPError):
        atlas_download.fetch("x.json", None, "https://a/x.json")
    assert network.calls == 1 and network.waits == []


def test_a_file_written_whole_or_not_at_all(monkeypatch, tmp_path):
    """The files the build writes (a source kept, the lists kept in tools/): aside then renamed;
    a write stopped halfway leaves the file as it was, and no part beside it."""
    path = tmp_path / "kept.json"
    atlas_download.written(path, b"before")

    def broken(self, data):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_bytes", broken)
    with pytest.raises(OSError):
        atlas_download.written(path, b"after")
    monkeypatch.undo()
    assert path.read_bytes() == b"before" and [p.name for p in tmp_path.iterdir()] == ["kept.json"]


# The release `sources` (tools/atlas_sources.py): a build finds there what it doesn't keep

import atlas_sources  # noqa: E402

NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/x.geojson"


def _release(tmp_path, files: dict[str, tuple[str, bytes]]):
    """A release made of `files` (name: (pin, bytes)), kept by a machine, archived as
    publish archives them; its downloads, by URL."""
    kept = tmp_path / "kept"
    entries = []
    for name, (pin, raw) in files.items():
        path = kept / atlas_sources.key(pin) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        entries.append({"file": f"{atlas_sources.key(pin)}/{name}", "pin": pin})
    out = tmp_path / "out"
    out.mkdir()
    title, held = atlas_sources.archive(entries, kept, out)
    served = {"r/index.json": json.dumps({"files": held}).encode(), f"r/{title}": (out / title).read_bytes()}
    asked = []

    def download(url: str) -> bytes:
        asked.append(url)
        if url not in served:
            raise urllib.error.HTTPError(url, 404, "Not Found", Message(), io.BytesIO())
        return served[url]

    return title, held, served, download, asked


def test_a_source_not_kept_is_the_releases_not_its_servers(tmp_path):
    """A machine (the CI's) without a source: the release's archive unpacked, every file of it
    kept, its server never asked; asked again, kept."""
    title, _, _, download, asked = _release(
        tmp_path, {"x.geojson": (NE, b"x"), "y.geojson": (NE.replace("x.", "y."), b"y")}
    )
    folder = tmp_path / "machine"
    sources = atlas_download.Sources(folder, keyed=True, release=atlas_sources.Release(folder, download, "r/"))

    def server():
        raise AssertionError("asked of its server")

    assert sources.get("x.geojson", NE, server) == b"x"
    assert sources.get("y.geojson", NE.replace("x.", "y."), server) == b"y"
    assert asked == ["r/index.json", f"r/{title}"]  # (one archive for both)
    assert title.startswith("natural-earth-5.1.2-") and title.endswith(".tar.xz")


def test_a_file_unlike_the_releases_index_refused(tmp_path):
    _, held, served, download, _ = _release(tmp_path, {"x.geojson": (NE, b"x")})
    for entry in held.values():
        entry["sha256"] = "0" * 64
    served["r/index.json"] = json.dumps({"files": held}).encode()
    folder = tmp_path / "machine"
    sources = atlas_download.Sources(folder, keyed=True, release=atlas_sources.Release(folder, download, "r/"))
    with pytest.raises(ValueError, match="not the one the index holds"):
        sources.get("x.geojson", NE, lambda: b"x")


def test_a_source_the_release_lacks_asked_of_its_server(tmp_path):
    """Not in the release (a pin changed since it was published), or the release out of
    reach: its server asked, as ever."""
    _, _, _, download, _ = _release(tmp_path, {"x.geojson": (NE, b"x")})
    other = NE.replace("v5.1.2", "v5.2.0")
    folder = tmp_path / "machine"
    sources = atlas_download.Sources(folder, keyed=True, release=atlas_sources.Release(folder, download, "r/"))
    assert sources.get("x.geojson", other, lambda: b"new") == b"new"

    def unreachable(url: str) -> bytes:
        raise urllib.error.URLError("offline")

    elsewhere = tmp_path / "elsewhere"
    sources = atlas_download.Sources(elsewhere, keyed=True, release=atlas_sources.Release(elsewhere, unreachable, "r/"))
    assert sources.get("x.geojson", NE, lambda: b"server") == b"server"


def test_the_cis_build_asks_no_server(monkeypatch, tmp_path):
    """The CI's builds (ATLAS_SOURCES_RELEASE_ONLY=1, its workflows): a source the release
    lacks stopped the build, never asked of its server, even kept on the machine (the CI's
    cache, a download of a run before): to be published first. The release out of reach: the
    same. One the release holds: read as ever."""
    _, _, _, download, _ = _release(tmp_path, {"x.geojson": (NE, b"x")})
    other = NE.replace("x.", "z.")

    def server():
        raise AssertionError("asked of its server")

    folder = tmp_path / "machine"
    release = atlas_sources.Release(folder, download, "r/")
    sources = atlas_download.Sources(folder, keyed=True, release=release, release_only=True)
    assert sources.get("x.geojson", NE, server) == b"x"
    with pytest.raises(ValueError, match=r"not in the sources' release.*publish it first"):
        sources.get("z.geojson", other, server)
    kept = sources.path("z.geojson", other)
    assert kept is not None
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_bytes(b"z")  # (kept by a run before, the release still without it)
    with pytest.raises(ValueError, match="not in the sources' release"):
        sources.get("z.geojson", other, server)

    def unreachable(url: str) -> bytes:
        raise urllib.error.URLError("offline")

    elsewhere = tmp_path / "elsewhere"
    release = atlas_sources.Release(elsewhere, unreachable, "r/")
    sources = atlas_download.Sources(elsewhere, keyed=True, release=release, release_only=True)
    with pytest.raises(ValueError, match="index not read"):
        sources.get("x.geojson", NE, server)
    monkeypatch.setenv(atlas_download.RELEASE_ONLY, "1")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    assert atlas_download.sources_for(None).release_only
    monkeypatch.delenv(atlas_download.RELEASE_ONLY)
    assert not atlas_download.sources_for(None).release_only


def test_every_source_a_build_reads_has_its_archive():
    """Each pin the builds use (tools/atlas.py, tools/icons.py) names its source and version:
    an archive of its own; a pin of another source refused, never archived nameless."""
    import atlas_parts
    import icons

    pins = {
        atlas_download.SOURCE + "ne_50m_lakes.geojson": ("natural-earth", "5.1.2"),
        atlas_download.CLDR.format("fr"): ("cldr", "46.0.0"),
        f"{atlas_past.OHM} {atlas_past.overpass_query('rel(id:1);out geom;')}": ("ohm", atlas_past.OHM_DATE[:10]),
        icons.SOURCE + "icons/harbor.svg": ("maki", icons.MAKI.removeprefix("v")),
        atlas_parts.DEMARCATION_URL: ("demarcation", "73760b9e"),
    }
    for pin, said in pins.items():
        assert atlas_sources.family(pin) == said
    with pytest.raises(ValueError, match="no source of the atlas"):
        atlas_sources.family("https://example.org/other.json")
    # (historical-basemaps, GPL-3.0, read by no build any more: its pin is another source's)
    with pytest.raises(ValueError, match="no source of the atlas"):
        atlas_sources.family(
            "https://raw.githubusercontent.com/aourednik/historical-basemaps/4b5039e/geojson/world_1914.geojson"
        )


def test_a_build_says_what_it_read_and_publish_adds_what_the_release_lacks(tmp_path):
    """A build writes the sources it read (dist/sources.json); publish archives only those the
    release lacks, one archive per source and pin, never an archive replaced (--dry-run here:
    GitHub told nothing)."""
    _, _, _, download, _ = _release(tmp_path, {"x.geojson": (NE, b"x")})
    folder = tmp_path / "kept"
    sources = atlas_download.Sources(folder, keyed=True)
    cldr = atlas_download.CLDR.format("fr")
    sources.get("x.geojson", NE, lambda: b"x")
    sources.get("cldr-fr.json", cldr, lambda: b"{}")
    dist = tmp_path / "dist"
    dist.mkdir()
    sources.write_used(dist / "sources.json")
    assert {e["pin"] for e in json.loads((dist / "sources.json").read_text())} == {NE, cldr}
    made = atlas_sources.publish(
        dist,
        folder,
        "o/r",
        True,
        lambda url: download(url.replace("https://github.com/o/r/releases/download/sources/", "r/")),
    )
    assert [p.name.split("-")[0] for p in made] == ["cldr"]


def test_a_build_with_a_folder_given_publishes_its_sources(tmp_path):
    """tools/release.sh <folder>: the build kept its sources in that folder, by name, and wrote
    no dist/sources.json (publish stopped, "No build's sources", or took a build of before's
    list). It writes it, each source by its key and name as the release indexes it, and where it
    lies; publish archives them from there. A build keeping none (--no-sources-cache) says so."""
    _, _, _, download, _ = _release(tmp_path, {"x.geojson": (NE, b"x")})
    given = tmp_path / "given"
    sources = atlas_download.Sources(given)
    cldr = atlas_download.CLDR.format("fr")
    sources.get("x.geojson", NE, lambda: b"x")
    sources.get("cldr-fr.json", cldr, lambda: b"{}")
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "sources.json").write_text(json.dumps([{"file": "old/stale.json", "pin": NE}]))  # (a build of before's)
    sources.write_used(dist / "sources.json")
    used = json.loads((dist / "sources.json").read_text())
    key = atlas_sources.key
    assert {e["file"] for e in used} == {f"{key(NE)}/x.geojson", f"{key(cldr)}/cldr-fr.json"}
    assert {e["path"] for e in used} == {str(given / "x.geojson"), str(given / "cldr-fr.json")}
    made = atlas_sources.publish(
        dist,
        tmp_path / "machine",  # (not where they lie)
        "o/r",
        True,
        lambda url: download(url.replace("https://github.com/o/r/releases/download/sources/", "r/")),
    )
    assert [p.name.split("-")[0] for p in made] == ["cldr"]

    nothing = atlas_download.Sources(None)
    nothing.get("cldr-fr.json", cldr, lambda: b"{}")
    nothing.write_used(dist / "sources.json")
    with pytest.raises(SystemExit, match="kept nowhere"):
        atlas_sources.publish(dist, tmp_path / "machine", "o/r", True, download)


def test_a_layers_states_asked_in_batches(monkeypatch):
    """A layer's two hundred states in one query stop OpenHistoricalMap's Overpass halfway: asked
    OHM_BATCH at a time, on the layer's day, their elements one answer; another query, whole."""
    asked = []

    def overpass(query):
        asked.append(query)
        ids = query.split("rel(id:")[1].split(")")[0].split(",") if "rel(id:" in query else ["0"]
        return json.dumps({"elements": [{"id": int(i)} for i in ids]}).encode()

    monkeypatch.setattr(atlas_past, "overpass", overpass)
    ids = [str(i) for i in range(1, 2 * atlas_past.OHM_BATCH + 2)]
    day = "2026-12-28T00:00:00Z"
    got = json.loads(atlas_past.overpass_whole(f"rel(id:{','.join(ids)});out geom;", day))
    assert [e["id"] for e in got["elements"]] == [int(i) for i in ids]
    assert len(asked) == 3 and all(f'[date:"{day}"]' in q for q in asked)
    asked.clear()
    atlas_past.overpass_whole("rel(id:1,2);out geom;")
    assert asked == [atlas_past.overpass_query("rel(id:1,2);out geom;")]


def test_a_later_layers_day_leaves_the_others_pins():
    """A layer read at a day of its own (OHM_DATES) is a layer, its day later than the others'."""
    assert set(atlas_past.OHM_DATES) <= set(atlas_past.LAYERS)
    assert all(day > atlas_past.OHM_DATE for day in atlas_past.OHM_DATES.values())
