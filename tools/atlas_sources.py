"""The sources tools/atlas.py reads, kept on GitHub: the release `sources` of the repository, one
archive per source and pin (Natural Earth 5.1.2's files, CLDR 46.0.0's, OpenHistoricalMap's
answers on OHM_DATE, Maki 8.0.1's icons, ETOPO 2022's relief model), and index.json,
each file's archive and sha256 by its key (its folder in the machine's sources folder: what
pins it). A build finds a source there before asking its server (tools/atlas.py, Sources): the
same atlas made again any day, on any machine, the CI's too, without OpenHistoricalMap's
Overpass; never a file whose sha256 is not the index's.

An archive is never replaced: a pin changed (a version raised, OHM_DATE moved, a layer's day)
adds one, named by its source, its pin and what it holds; index.json, uploaded last, alone is
rewritten. `publish` adds what a build read (its dist/sources*.json) and the release lacks:

  python tools/atlas_sources.py publish [--dry-run] [--dist <folder>] [--repo <owner/name>]

gh signed in. --dry-run: the archives made, what GitHub would be told said, nothing sent.
"""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import threading
import urllib.error
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "cchabanois/notosaurus-atlas"
TAG = "sources"
# (another release's, ATLAS_SOURCES_URL: a fork's, a test's file:// folder)
URL = os.environ.get("ATLAS_SOURCES_URL") or f"https://github.com/{REPOSITORY}/releases/download/{TAG}/"

# Each source by its pin: its name in an archive's, its version or day
FAMILIES = (
    (re.compile(r"https://raw\.githubusercontent\.com/nvkelso/natural-earth-vector/v([\d.]+)/"), "natural-earth"),
    (re.compile(r"https://cdn\.jsdelivr\.net/npm/cldr-localenames-full@([\d.]+)/"), "cldr"),
    (re.compile(r"https://overpass-api\.openhistoricalmap\.org/api/interpreter .*\[date:\"(\d{4}-\d\d-\d\d)"), "ohm"),
    (re.compile(r"https://raw\.githubusercontent\.com/mapbox/maki/v([\d.]+)/"), "maki"),
    (re.compile(r"https://www\.ngdc\.noaa\.gov/mgg/global/relief/ETOPO(\d{4})/"), "etopo"),
    # (no version in its URL: its dataset's own id, the release keeping the file as it was read)
    (re.compile(r"https://departement-ain\.opendata\.arcgis\.com/api/download/v1/items/([0-9a-f]{8})"), "demarcation"),
)


def key(pin: str) -> str:
    """A source's folder among the machine's sources: what pins it (its URL at a version, an
    Overpass query at its day), hashed."""
    return hashlib.sha256(pin.encode()).hexdigest()[:16]


def family(pin: str) -> tuple[str, str]:
    """A source's name and its pin's version or day, by its pin: ("ohm", "2026-11-01")."""
    for pattern, name in FAMILIES:
        found = pattern.match(pin)
        if found:
            return name, found.group(1)
    raise ValueError(f"no source of the atlas pinned so (tools/atlas_sources.py, FAMILIES): {pin[:120]}")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class Release:
    """The release `sources` as a build reads it: its index fetched once, an archive once,
    unpacked into the machine's sources folder, each file checked by its sha256. Unreachable,
    or without the file: none (the source then asked of its server, as ever, unless the build
    reads the release alone: tools/atlas.py's Sources, `release_only`)."""

    def __init__(self, folder: Path, download: Callable[[str], bytes], url: str = URL) -> None:
        self.folder, self.download, self.url = folder, download, url
        self.lock = threading.Lock()
        self.files: dict | None = None
        self.unread: Exception | None = None  # (why its index could not be read)

    def index(self) -> dict:
        with self.lock:
            if self.files is None:
                try:
                    self.files = json.loads(self.download(self.url + "index.json"))["files"]
                except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
                    self.unread = e
                    print(
                        f"The sources' release ({self.url}): none read ({e}), each source asked of its server",
                        file=sys.stderr,
                    )
                    self.files = {}
            return self.files

    def holds(self, name: str, pin: str) -> bool:
        """Whether the release holds the file `name` at `pin`; its index out of reach refused
        (never taken for a release without it)."""
        files = self.index()
        if self.unread is not None:
            raise ValueError(f"The sources' release ({self.url}): its index not read ({self.unread})")
        return f"{key(pin)}/{name}" in files

    def get(self, name: str, pin: str) -> bytes | None:
        """The file `name` at `pin`, from its archive (unpacked whole, every file of it checked);
        none when the release lacks it."""
        entry = self.index().get(f"{key(pin)}/{name}")
        if entry is None:
            return None
        with self.lock:
            path = self.folder / key(pin) / name
            if not path.is_file():
                raw = self.download(self.url + entry["archive"])
                with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as tar:
                    for member in tar.getmembers():
                        held = self.files.get(member.name) if self.files else None
                        if held is None:  # (SOURCES.txt: what the archive holds, said)
                            continue
                        data = tar.extractfile(member).read()  # type: ignore[union-attr]
                        if sha256(data) != held["sha256"]:
                            raise ValueError(f"{entry['archive']}: {member.name} is not the one the index holds")
                        target = self.folder / member.name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        aside = target.with_name(f".{target.name}.{os.getpid()}.part")
                        aside.write_bytes(data)
                        aside.replace(target)
            raw = path.read_bytes()
        if sha256(raw) != entry["sha256"]:
            raise ValueError(f"{path}: not the {name} the sources' release holds")
        return raw


def lying(entry: dict, folder: Path) -> Path:
    """Where a source a build read lies: the path its build said (a folder given keeps it by
    name), else the machine's sources folder, by its key and name."""
    return Path(entry["path"]) if "path" in entry else folder / entry["file"]


def archive(entries: list[dict], folder: Path, out: Path) -> tuple[str, dict]:
    """One source's files at one pin in an archive of their own: its name (the source, its
    pin, a hash of what it holds) and its files' index entries."""
    ((name, version),) = {family(e["pin"]) for e in entries}
    files, paths = {}, {}
    for e in sorted(entries, key=lambda e: e["file"]):
        paths[e["file"]] = lying(e, folder)
        files[e["file"]] = {"sha256": sha256(paths[e["file"]].read_bytes()), "pin": e["pin"]}
    digest = sha256(json.dumps({f: v["sha256"] for f, v in files.items()}, sort_keys=True).encode())[:8]
    title = f"{name}-{version}-{digest}.tar.xz"
    said = "".join(f"{f}\n  {v['pin'][:300]}\n" for f, v in files.items())
    # (xz on every core: Python's lzma has one, some twenty minutes for OpenHistoricalMap's
    # 1.9 GB; what it writes Python's lzma reads)
    with (out / title).open("wb") as target:
        xz = subprocess.Popen(["xz", "-9", "-T0", "-c"], stdin=subprocess.PIPE, stdout=target)
        assert xz.stdin is not None
        with tarfile.open(fileobj=xz.stdin, mode="w|") as tar:
            for f in files:
                tar.add(paths[f], arcname=f)
            info = tarfile.TarInfo("SOURCES.txt")
            info.size = len(said.encode())
            tar.addfile(info, io.BytesIO(said.encode()))
        xz.stdin.close()
        if xz.wait() != 0:
            raise OSError(f"xz failed on {title}")
    return title, {f: {**v, "archive": title} for f, v in files.items()}


def publish(dist: Path, folder: Path, repository: str, dry: bool, download: Callable[[str], bytes]) -> list[Path]:
    """What the builds of `dist` read (sources*.json) and the release lacks: in new archives,
    uploaded, then index.json (said only, `dry`); the archives made."""
    read = {}
    for manifest in sorted(dist.glob("sources*.json")):
        for e in json.loads(manifest.read_text(encoding="utf-8")):
            read[e["file"]] = e
    if not read:
        sys.exit(f"No build's sources in {dist} (sources*.json: tools/atlas.py and tools/icons.py write them)")
    nowhere = sorted(f for f, e in read.items() if e.get("kept") is False)
    if nowhere:
        sys.exit(
            f"Sources a build read and kept nowhere (--no-sources-cache): {', '.join(nowhere[:5])}…"
            " build again keeping them (the machine's folder, or a folder given) to publish them"
        )
    url = f"https://github.com/{repository}/releases/download/{TAG}/"
    try:
        files = json.loads(download(url + "index.json"))["files"]
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        files = {}
    missing = defaultdict(list)
    for f, e in read.items():
        raw = lying(e, folder).read_bytes()
        if f in files:
            if files[f]["sha256"] != sha256(raw):
                sys.exit(f"{f}: kept here unlike the release's (its pin's source changed?): neither replaced")
            continue
        missing[family(e["pin"])].append(e)
    if not missing:
        print(f"The release {TAG} holds every source the build read ({len(read)}).")
        return []
    # (the archives made aside, gone once sent)
    with tempfile.TemporaryDirectory(prefix="atlas-sources-") as aside:
        out = Path(aside)
        made = []
        for entries in missing.values():
            title, held = archive(entries, folder, out)
            files.update(held)
            made.append(out / title)
            print(f"{title}: {len(held)} files, {(out / title).stat().st_size / 1e6:.1f} MB")
        (out / "index.json").write_text(json.dumps({"files": files}, indent=1, sort_keys=True) + "\n", encoding="utf-8")

        def github(*args: str) -> None:
            if dry:
                print("(dry run) gh", " ".join(args))
            else:
                subprocess.run(["gh", *args], check=True)

        exists = (
            dry
            or subprocess.run(["gh", "release", "view", TAG, "--repo", repository], capture_output=True).returncode == 0
        )
        if not exists:
            github(
                "release", "create", TAG, "--repo", repository, "--prerelease", "--title", "The atlas's sources",
                "--notes", "The sources tools/atlas.py reads, one archive per source and pin, index.json their "
                "files (tools/atlas_sources.py). Never a version of the packages.",
            )  # fmt: skip
        # (the archives first, index.json last: a release never indexes an archive it lacks)
        github("release", "upload", TAG, "--repo", repository, *map(str, made))
        github("release", "upload", TAG, "--repo", repository, "--clobber", str(out / "index.json"))
        return made


def main() -> None:
    sys.path.insert(0, str(ROOT / "tools"))
    import atlas_download

    arguments = sys.argv[1:]
    if not arguments or arguments[0] != "publish":
        sys.exit(__doc__)

    def option(flag: str, default: str) -> str:
        return arguments[arguments.index(flag) + 1] if flag in arguments else default

    publish(
        Path(option("--dist", str(ROOT / "dist"))),
        atlas_download.sources_folder(),
        option("--repo", REPOSITORY),
        "--dry-run" in arguments,
        lambda url: atlas_download.fetch("", None, url),
    )


if __name__ == "__main__":
    main()
