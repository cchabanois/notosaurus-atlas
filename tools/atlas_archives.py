"""The atlas's two packages as their archives ship them (tools/atlas.py builds them): their
folders, their typst.toml and version, the files each ships beside its data, the data files
encoded (CBOR, outlines by delta, rings in arcs, the past's rings in its periods' tables), the
archives written."""

import gzip
import io
import json
import re
import tarfile
import tomllib
from pathlib import Path

import cbor2
from atlas_elevation import THRESHOLDS

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist"
# The two packages, one build: the present (today's countries, cities, regions, rivers, reliefs,
# waters, sea ways) and the past (the borders of past years, a map giving them to the present's).
# Each folder's typst.toml shipped as it is, its name and version the archive's; one version
# for both (the past's lib.typ imports the present's at it)
PRESENT, PAST = "notosaurus-atlas", "notosaurus-atlas-history"
PACKAGES = {name: ROOT / "packages" / name for name in (PRESENT, PAST)}
TOMLS = {name: (folder / "typst.toml").read_text(encoding="utf-8") for name, folder in PACKAGES.items()}
VERSION = tomllib.loads(TOMLS[PRESENT])["package"]["version"]


# What each archive ships beside its data: its lib.typ, its README.md, its LICENSE (the repository's: MIT), its
# NOTICE (which file is under what), the licences' texts its data's sources ask to go with them
# (LICENSE-CLDR: CLDR_LICENCE's), committed
# in its folder; the present's code, internal.typ and the files it imports (in their order), and
# its geometry plugin (geometry.wasm, built from plugin/ by tools/plugin.sh, CI's build committed)
# and the notices of what is compiled into it (LICENSE-Rust)
PRESENT_CODE = (
    "plugin.typ",
    "data.typ",
    "geometry.typ",
    "names.typ",
    "find.typ",
    "ways.typ",
    "read.typ",
    "frame.typ",
    "labels.typ",
    "draw.typ",
    "around.typ",
    "internal.typ",
)
SHIPPED = {
    PRESENT: (
        "lib.typ",
        *PRESENT_CODE,
        "geometry.wasm",
        "LICENSE-Rust",
        "README.md",
        "NOTICE",
        "LICENSE-CLDR",
        "icons.json",
        "LICENSE-Maki",
    ),
    PAST: ("lib.typ", "internal.typ", "README.md", "NOTICE", "LICENSE-CC-BY-4.0", "LICENSE-CC-BY-3.0-IGO"),
}


def check_packages() -> None:
    """The two packages at one version, the past's lib.typ importing the present's at it."""
    for name, toml in TOMLS.items():
        package = tomllib.loads(toml)["package"]
        if (package["name"], package["version"]) != (name, VERSION):
            raise SystemExit(f"{name}'s typst.toml: {package['name']} {package['version']}, not {name} {VERSION}")
    lib = "".join((PACKAGES[PAST] / f).read_text(encoding="utf-8") for f in ("lib.typ", "internal.typ"))
    imported = set(re.findall(rf'"@preview/{PRESENT}:([\d.]+)"', lib))
    if imported != {VERSION}:
        raise SystemExit(
            f"{PAST}'s lib.typ and internal.typ import {PRESENT} {', '.join(sorted(imported))}, not {VERSION}"
        )


def write_archive(path: Path, contents: dict[str, str | bytes]) -> None:
    """A package's archive (its files' text or bytes): gzip's header without a date (mtime=0),
    as the files': the same sources, the same archive."""
    with (
        path.open("wb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as packed,
        tarfile.open(fileobj=packed, mode="w") as tar,
    ):
        for name, content in contents.items():
            data = content.encode() if isinstance(content, str) else content
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            tar.addfile(info, io.BytesIO(data))


def shipped(name: str) -> dict[str, str | bytes]:
    """A package's own files, its typst.toml first (text; the plugin's bytes)."""
    licence = (ROOT / "LICENSE").read_text(encoding="utf-8")
    read = lambda path: path.read_bytes() if path.suffix == ".wasm" else path.read_text(encoding="utf-8")  # noqa: E731
    files = {file: read(PACKAGES[name] / file) for file in SHIPPED[name]}
    return {"typst.toml": TOMLS[name], "LICENSE": licence, **files}


def with_ways(layer: dict, ways: dict) -> dict:
    """A past layer as shipped: each state by the sea with its nodes off its coast ("s", sorted,
    stored as the first and each one's difference to the one before: some 130 KB the 20 layers,
    not 1.7 MB; find.typ's coast-nodes reads them back) and "p", a port off an island's coast,
    as ways.cbor's countries (seaways' "past")."""

    def own(entry: dict) -> dict:
        nodes = entry["s"]
        return entry | {"s": [b - a for a, b in zip([0, *nodes], nodes, strict=False)]}

    return layer | {
        "countries": {code: c | own(ways[code]) if code in ways else c for code, c in layer["countries"].items()}
    }


def _data(data) -> bytes:
    """A data file as a package ships it: CBOR (Typst's cbor reads it), some 45 % lighter than
    JSON's text unpacked (a few % once gzipped), a map drawn in the same time; what JSON held
    (its keys text, its tuples lists), the same values for the map."""
    return cbor2.dumps(json.loads(json.dumps(data, ensure_ascii=False)))


def delta(points: list) -> list[int]:
    """A ring or a line as a package stores it: flat, its first point, then each point's
    difference to the one before ([948, 4281, -3, -15, …]: a third lighter than the points
    themselves, gzip's a third too); lib.typ's unring reads it back."""
    out: list[int] = []
    x0 = y0 = 0
    for x, y in points:
        out += [x - x0, y - y0]
        x0, y0 = x, y
    return out


def undelta(flat: list[int]) -> list[list[int]]:
    """A ring or a line stored by delta, its points again (lib.typ's unring)."""
    out: list[list[int]] = []
    x = y = 0
    for i in range(0, len(flat), 2):
        x, y = x + flat[i], y + flat[i + 1]
        out.append([x, y])
    return out


def encoded(data, outlines: bool = False):
    """A data file as a package ships it: every place's rings ("r"; "x", a part's on its finer
    grid) and lines ("l") stored by delta, at any depth; `outlines`: a file of rings by code
    (coarse.cbor, borders' coarse)."""
    if outlines:
        return {code: [delta(ring) for ring in rings] for code, rings in data.items()}
    if isinstance(data, dict):
        return {
            k: [delta(p) for p in v] if k in ("r", "l", "x") and isinstance(v, list) else encoded(v)
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [encoded(v) for v in data]
    return data


def _outlines(data, outlines: bool = False) -> bytes:
    """A data file with outlines (atlas.cbor, rivers, reliefs, waters, regions, borders), as shipped."""
    return _data(encoded(data, outlines))


# How many numbers a past period's table of rings holds at most, as a multiple of its largest
# layer's own (a map of one year reads its period's table whole, while a coast that never moved
# is stored again in each period's). At 7, the 25 layers in two periods, 1812 to 1948 and 1950 to
# 1990 (the coarse ones to 1946, from 1948). Measured on the 24 layers before 1840's: two periods
# 2.42 MB, not 2.90 as five, a map some 0.03 s longer (Belgium in 1914, 0.96 s for 0.94); one
# table for all, 0.1 MB lighter still, up to 0.08 s longer
RING_TABLE = 7


def periods(rings: dict[int, list]) -> list[list[int]]:
    """The past's years cut in periods, each one table of its layers' rings (`rings`: each
    year's, encoded): a period takes the next year while its table's numbers stay within
    RING_TABLE times its largest layer's own; else that year starts the next."""
    numbers = lambda table: sum(len(r) for r in table)  # noqa: E731
    out: list[list[int]] = []
    table: set[tuple] = set()
    largest = 0
    for year in sorted(rings):
        own = {tuple(r) for r in rings[year]}
        largest = max(largest, numbers(own))
        if out and numbers(table | own) <= RING_TABLE * largest:
            out[-1].append(year)
            table |= own
        else:
            out.append([year])
            table, largest = own, numbers(own)
    return out


def indexed(rings: list, table: dict[tuple, int]) -> list[int]:
    """Rings as their indices in `table` (by their numbers), a ring it lacks added to it."""
    return [table.setdefault(tuple(r), len(table)) for r in rings]


def shared_rings(layers: dict[int, dict], kind: str = "") -> dict[str, dict | list]:
    """The past's layers as shipped (encoded): borders/<year><kind>.cbor, `kind` "" (a layer's
    states, each its rings "r") or "-coarse" (a layer's coarse outlines by code), each ring the
    index of its numbers in its period's table (`periods`), borders/rings-<first year><kind>.cbor,
    named in the file ("rings"): a ring the same in several years (a state's outline unchanged)
    stored once, 4,469 rings in the 20 layers, not 24,977. A layer's table holds its rings in
    arcs ({"arcs", "rings"}: `arced`), a border two states share, or a state's versions across
    the period, stored once (a coarse layer's table its rings, by delta: in arcs, a coarse
    outline's border is a few points, its arcs' own numbers more than they save). The
    history's `layer` and `coarse` (its internal.typ) put the rings back."""
    lists = (
        (lambda layer: layer.values())
        if kind
        else (lambda layer: [s.get("r", []) for s in layer["countries"].values()])
    )
    files: dict[str, dict | list] = {}
    for years in periods({year: [r for rs in lists(layer) for r in rs] for year, layer in layers.items()}):
        name = f"rings-{years[0]}{kind}"
        table: dict[tuple, int] = {}
        for year in years:
            layer = layers[year]
            if kind:
                shipped = {"rings": name, "countries": {code: indexed(rs, table) for code, rs in layer.items()}}
            else:
                countries = {
                    code: s | {"r": indexed(s["r"], table)} if "r" in s else s for code, s in layer["countries"].items()
                }
                shipped = {"rings": name} | layer | {"countries": countries}
            files[f"borders/{year}{kind}.cbor"] = shipped
        if kind:
            files[f"borders/{name}.cbor"] = [list(r) for r in table]
        else:
            arcs, refs = arced([undelta(list(r)) for r in table])
            files[f"borders/{name}.cbor"] = {"arcs": arcs, "rings": refs}
    return files


def arced(rings: list) -> tuple[list[list[int]], list[list[int]]]:
    """Rings (each its points, not closed) cut in arcs, TopoJSON's way, each arc stored once:
    (the arcs, each ring the arcs it is made of). Neighbours simplified together share their
    border's points (`simplified_together`), and a state's versions across years most of
    theirs: a ring is cut at its first point and wherever the rings passing by change (a
    point whose neighbours in one ring, or at one pass, are not those it has in another), so
    that a stretch two rings share is one arc, the same points, one ring going along it and
    the other back (~i: arc i backwards). Each arc's points by delta from the one before it, the first arc's first from
    (0, 0), each next arc's first from the last arc's last (they mostly follow each other).
    A ring again: its arcs' points one after the other, each arc's first (the last one's last)
    once, its last point (its first again) left out; the same points from the same one, the
    same way round (data.typ's arced)."""
    seen: dict[tuple, tuple] = {}
    junctions: set[tuple] = set()
    for ring in rings:
        points = [tuple(p) for p in ring]
        junctions.add(points[0])
        for i, p in enumerate(points):
            a, b = points[i - 1], points[(i + 1) % len(points)]
            if seen.setdefault(p, min((a, b), (b, a))) != min((a, b), (b, a)):
                junctions.add(p)
    found: dict[tuple, int] = {}
    arcs: list[list[int]] = []
    x0 = y0 = 0
    refs: list[list[int]] = []
    for ring in rings:
        points = [tuple(p) for p in ring]
        own: list[int] = []
        arc = [points[0]]
        for p in points[1:] + points[:1]:
            arc.append(p)
            if p not in junctions:
                continue
            key = tuple(arc)
            if key in found:
                own.append(found[key])
            elif key[::-1] in found:
                own.append(~found[key[::-1]])
            else:
                found[key] = len(arcs)
                own.append(len(arcs))
                flat: list[int] = []
                for x, y in arc:
                    flat += [x - x0, y - y0]
                    x0, y0 = x, y
                arcs.append(flat)
            arc = [p]
        refs.append(own)
    return arcs, refs


def arced_regions(data: dict) -> dict:
    """A country's regions as shipped (regions/<code>.cbor): their rings, units', groups' and
    the outline's (they tile the same land, each border shared), in arcs (`arced`), "arcs"
    holding them, each ring ("r") its arcs."""
    items = [*data["units"], *data["groups"], data["outline"]]
    arcs, refs = arced([r for item in items for r in item.get("r", [])])
    left = iter(refs)
    take = lambda item: item | {"r": [next(left) for _ in item["r"]]} if "r" in item else item  # noqa: E731
    return {
        "arcs": arcs,
        "units": [take(u) for u in data["units"]],
        "groups": [take(g) for g in data["groups"]],
        "outline": take(data["outline"]),
    }


# The rings of a country's outlines for a regional map (fine/<code>.cbor), in the order its
# arcs are stored: its own ("r") first, so that a map drawing the country alone (data.typ's
# fine-outline) reads only the arcs before the last it needs; then its regions' outline ("o")
# and the waters it closes ("h"), its units ("u"), its groups ("g")
FINE_RINGS = ("r", "w", "o", "h", "u", "g")


def arced_fine(found: dict) -> dict:
    """A country's outlines for a regional map as shipped (fine/<code>.cbor): its own rings
    ("r") and the waters they close ("w"), its regions' units' and groups' ("u", "g": each place
    its rings "r"), the outline they make ("o") and the waters it closes ("h"), in arcs (`arced`: a border between two
    départements is their régions' too, often the country's), stored once, "arcs" holding them
    in FINE_RINGS' order, each ring its arcs; the file's keys as they were."""
    places = {k: found[k] if k in ("u", "g") else [{"r": found[k]} if k == "r" else found[k]] for k in found}
    order = [k for k in FINE_RINGS if k in places]
    arcs, refs = arced([r for k in order for place in places[k] for r in place["r"]])
    left = iter(refs)
    shipped = {k: [place | {"r": [next(left) for _ in place["r"]]} for place in places[k]] for k in order}
    return {"arcs": arcs} | {k: v if k in ("u", "g") else v[0]["r"] if k == "r" else v[0] for k, v in shipped.items()}


def without_fine(items: list) -> list:
    """Places without the lines and rings kept for a regional map ("_fine": fine/<kind>.cbor's)."""
    return [{k: v for k, v in item.items() if k != "_fine"} for item in items]


def fine_of(items: list) -> list:
    """Each place's lines and rings for a regional map, in its file's order (empty: none finer)."""
    return [item.get("_fine", {}) for item in items]


def present_files(
    world: dict,
    ways: dict,
    kinds: dict,
    lands: dict,
    closed: dict,
    divisions: dict,
    arcs: dict,
    coarse: dict,
    names: dict,
    elevation: dict | None = None,
) -> dict[str, str | bytes]:
    """notosaurus-atlas's files: its own (shipped), atlas.cbor (`world`'s countries with their name
    points, ways.cbor's), rivers.cbor, reliefs.cbor and waters.cbor (`kinds`), ways.cbor, the
    regions (`arcs`, arced_regions'), coarse.cbor, names.cbor, elevation/<level>.cbor (`elevation`:
    tools/atlas_elevation.py's levels), and fine/: each country's finer outline, the waters it
    closes and its regions (`lands`, `closed`, `divisions`; in arcs, arced_fine), each kind's lines
    and rings (fine/<kind>.cbor), atlas.cbor listing the countries that have one."""
    present = shipped(PRESENT)
    # (every outline stored by delta: encoded; ways.cbor's nodes are no line, names.cbor none)
    # (each country's name point, ways.cbor's, in atlas.cbor too: a map naming its countries reads
    # no ways.cbor, three times larger, unless it has routes or flows)
    points = {code: c["at"] for code, c in ways["countries"].items()}
    countries = {code: c | ({"at": points[code]} if code in points else {}) for code, c in world["countries"].items()}
    fine = {}
    for code in sorted(set(lands) | set(divisions)):
        found = {"r": lands[code]} if code in lands else {}
        found |= {"w": {"r": closed[code]}} if code in lands and closed.get(code) else {}
        if code in divisions:
            d = divisions[code]
            found |= {"u": [{"r": r} for r in d["u"]], "g": [{"r": r} for r in d["g"]], "o": {"r": d["o"]}}
            found |= {"h": {"r": d["h"]}} if d.get("h") else {}
        fine[f"fine/{code}.cbor"] = _data(arced_fine(found))
    present |= {
        "atlas.cbor": _outlines(
            {k: v for k, v in world.items() if k != "years"}
            | {"countries": countries, "lakes": without_fine(world["lakes"])}
            | {"fine": sorted(n.removeprefix("fine/").removesuffix(".cbor") for n in fine)}
        ),
        "fine/lakes.cbor": _outlines(fine_of(world["lakes"])),
    }
    present |= fine
    present |= {name: _outlines(without_fine(items)) for name, items in kinds.items()}
    present["ways.cbor"] = _data({k: v for k, v in ways.items() if k != "past"})
    present |= {f"fine/{name}": _outlines(fine_of(items)) for name, items in kinds.items()}
    present |= {f"regions/{code}.cbor": _data(data) for code, data in arcs.items()}
    # Each country's outline for a wide frame (a world map drawn as fast as a country's)
    present["coarse.cbor"] = _outlines(coarse, outlines=True)
    present["names.cbor"] = _data({"regions": names["regions"]})
    # The elevation's levels (tools/atlas_elevation.py: their rings by delta already); the fine
    # one in tiles (its bands'), its file their list, each tile a file of its own
    levels = dict(elevation or {})
    tiles = {name: tile for band in levels.pop("fine", []) for name, tile in band.items()}
    present |= {f"elevation/{level}.cbor": _data(data) for level, data in levels.items()}
    if tiles:
        index = [{"b": tiles[name]["b"], "f": name} for name in sorted(tiles)]
        present["elevation/fine.cbor"] = _data({"t": list(THRESHOLDS), "c": index})
        present |= {f"elevation/fine/{n}.cbor": _data({"l": t["l"], "i": t["i"]}) for n, t in sorted(tiles.items())}
    return present


def past_files(world: dict, names: dict, states: dict, coarse: dict, ways: dict) -> dict[str, str | bytes]:
    """notosaurus-atlas-history's files: its own, history.cbor, and each layer's states (with
    their nodes off their coasts, `ways`) and coarse outlines, their rings in their period's
    table (a ring the same from one year to the next once)."""
    past = shipped(PAST)
    past["history.cbor"] = _data({"years": world["years"], "states": names["states"]})
    fine = {year: encoded(with_ways(state, ways.get(str(year), {}))) for year, state in states.items()}
    coarse_layers = {year: encoded(coarse[year], outlines=True) for year in states}
    past |= {name: _data(data) for name, data in (shared_rings(fine) | shared_rings(coarse_layers, "-coarse")).items()}
    return past


def write_archives(packages: tuple) -> None:
    """Each package's archive (its name, its files' contents) written in TARGET, an older
    version's taken out, its size and its files' printed."""
    TARGET.mkdir(exist_ok=True)
    for name, contents in packages:
        for old in TARGET.glob(f"{name}-[0-9]*.tar.gz"):
            old.unlink()
        archive = TARGET / f"{name}-{VERSION}.tar.gz"
        write_archive(archive, contents)
        kb = lambda files: sum(len(c.encode() if isinstance(c, str) else c) for c in files) // 1024  # noqa: E731
        folders = ("regions/", "fine/", "borders/", "elevation/")
        sizes = [f"{n} {kb([c])} KB" for n, c in contents.items() if not n.startswith(folders)]
        sizes += [f"{f} {kb(c for n, c in contents.items() if n.startswith(f))} KB" for f in folders]
        print(
            f"{archive.relative_to(ROOT)}: {archive.stat().st_size // 1024} KB, {len(contents)} files",
            f"({', '.join(sizes)})",
        )
