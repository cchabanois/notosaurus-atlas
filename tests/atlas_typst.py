"""What the tests draw maps with: the two packages as Typst reads them (preview/<name>/<version>/),
their data from built archives, their lib.typ the checkout's (a change of a function tried on
the data as it is), the checkout's typst.toml (its version) too, unpacked once a process in a
folder of their own.

The archives: in $ATLAS_DIST, else dist/ (tools/atlas.py's, or a release's downloaded: `gh
release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist`, as CI
does), each package's at the checkout's version, else its newest. An atlas whose data is JSON
(0.23.0's drafts and older) is refused: the checkout's data.typ reads CBOR.

A map is drawn as Notosaurus draws it (its figures' "map" family): on a page as large as the map,
in DejaVu Sans (tests/fonts/), no other font, nothing downloaded; with notosaurus-atlas's map,
or notosaurus-atlas-history's (`past=True`: a map of a past year)."""

import atexit
import functools
import json
import os
import re
import shutil
import tarfile
import tempfile
import tomllib
from pathlib import Path

import cbor2
import typst

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "tests" / "fonts"
# The packages of others an example imports beside the atlas (docs.OTHERS: flagada's flags),
# downloaded once by Typst from Typst Universe and kept here, as Typst keeps them itself
PACKAGE_CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "typst" / "packages"
PRESENT, PAST = "notosaurus-atlas", "notosaurus-atlas-history"
FOLDERS = {name: ROOT / "packages" / name for name in (PRESENT, PAST)}
VERSION = tomllib.loads((FOLDERS[PRESENT] / "typst.toml").read_text(encoding="utf-8"))["package"]["version"]


def preamble(package: str) -> str:
    return (
        '#set text(font: "DejaVu Sans")\n'
        "#set page(width: auto, height: auto, margin: 6pt)\n"
        f'#import "@preview/{package}:{VERSION}": map, population\n'
    )


class Refused(Exception):
    """Typst refused the map (the map function's panic, or a mistake): its message."""


def _version(path: Path, name: str) -> tuple[int, ...] | None:
    found = re.fullmatch(re.escape(name) + r"-(\d+)\.(\d+)\.(\d+)\.tar\.gz", path.name)
    return tuple(map(int, found.groups())) if found else None


def archive(name: str) -> Path | None:
    """A package's built archive, at the checkout's version, else its newest; none."""
    dist = Path(os.environ.get("ATLAS_DIST") or ROOT / "dist")
    own = dist / f"{name}-{VERSION}.tar.gz"
    if own.is_file():
        return own
    built = sorted((p for p in dist.glob(f"{name}-*.tar.gz") if _version(p, name)), key=lambda p: _version(p, name))
    return built[-1] if built else None


def _files(path: Path) -> dict[str, bytes]:
    with tarfile.open(path, mode="r:gz") as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}  # type: ignore[union-attr]


def data() -> dict[str, dict[str, bytes]]:
    """Each package's data files, by their names."""
    present, past = archive(PRESENT), archive(PAST)
    if present is None and os.environ.get("ATLAS_QUICK"):
        # (the quick job, tests.yml's: no atlas built, the tests that draw maps left to the full one)
        import pytest

        pytest.skip("needs the built atlas (ATLAS_QUICK: the tests that need none only)")
    if present is None:
        raise FileNotFoundError(
            "No built atlas: run tools/atlas.py, or download a release's archives into dist/ "
            "(gh release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist)"
        )
    files = _files(present)
    if "atlas.cbor" not in files:
        raise FileNotFoundError(f"{present.name}: its data JSON, not CBOR (an older atlas): run tools/atlas.py")
    if past is None:
        raise FileNotFoundError(f"No built {PAST} beside {present.name}: run tools/atlas.py")
    keep = lambda files: {n: d for n, d in files.items() if n.endswith(".cbor")}  # noqa: E731
    return {PRESENT: keep(files), PAST: keep(_files(past))}


@functools.cache
def packages() -> Path:
    """The packages' folder Typst reads: each package's data, the checkout's own files."""
    folder = Path(tempfile.mkdtemp(prefix="notosaurus-atlas-tests-"))
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    for name, files in data().items():
        package = folder / "preview" / name / VERSION
        for file, content in files.items():
            (package / file).parent.mkdir(parents=True, exist_ok=True)
            (package / file).write_bytes(content)
        for own in FOLDERS[name].iterdir():
            if own.is_file():
                shutil.copy(own, package / own.name)
    return folder


# The geometry plugin's config of an equirectangular map (internals' plugin.typ builders), each
# setting's Typst code by default: the atlas's points on the page as they are (a raw unit an atlas
# unit, the origin the frame's top left), the frame the whole plane, seen at no other turn
PLUGIN_PAGE = {
    "x-scale": "1",
    "x0": "0",
    "y0": "0",
    "unit": "1",
    "left": "-1e9",
    "right": "1e9",
    "bottom": "-1e9",
    "top": "1e9",
    "cx": "0",
    "cy": "0",
    "w": "2e9",
    "h": "2e9",
    "spans": "(0,)",
}
PLUGIN_CLIP = {
    "step": "1",
    "fx0": "-1e9",
    "fx1": "1e9",
    "fy0": "-1e9",
    "fy1": "1e9",
    "full": "360 * atlas-scale",
    "edge": "180 * atlas-scale",
    "world-edge": "false",
    "before-cell": "1",
    "antipode": "none",
    "curved": "false",
    "pole": "false",
}


def plugin_config(**settings: str) -> str:
    """The geometry plugin's config of an equirectangular map, its three levels as plugin.typ's
    builders make them (Typst code, for `internals`): PLUGIN_PAGE's and PLUGIN_CLIP's settings,
    `settings` replacing some (Typst code each, by their names, `_` for `-`: `unit="0.02pt / RAW"`)."""
    settings = {key.replace("_", "-"): value for key, value in settings.items()}
    unknown = settings.keys() - PLUGIN_PAGE.keys() - PLUGIN_CLIP.keys()
    assert not unknown, unknown

    def named(defaults: dict[str, str]) -> str:
        return ", ".join(f"{key}: {settings.get(key, value)}" for key, value in defaults.items())

    projection = (
        'projection-config("equirectangular", 1, atlas-scale,'
        ' plane-of("equirectangular", 1, atlas-scale, 0, 0, 0, 0).consts)'
    )
    return f"clip-config(page-config({projection}, {named(PLUGIN_PAGE)}), {named(PLUGIN_CLIP)})"


def atlas_folder(name: str = PRESENT) -> Path:
    """A package as Typst reads it (unpacked)."""
    return packages() / "preview" / name / VERSION


def _with_map(body: str, past: bool, run, files: dict[str, bytes] | None = None):
    """`run(path, typst's arguments)` on a document of the map `body` (notosaurus-atlas-history's
    when `past`), as Notosaurus draws it, `files` beside it (by their names: a GeoJSON it reads);
    Refused when Typst refuses it (its message)."""
    with tempfile.TemporaryDirectory(prefix="notosaurus-atlas-map-") as tmp:
        for name, content in (files or {}).items():
            (Path(tmp) / name).write_bytes(content)
        path = Path(tmp) / "map.typ"
        path.write_text(preamble(PAST if past else PRESENT) + body.strip() + "\n", encoding="utf-8")
        arguments = {
            "root": tmp,
            "package_path": str(packages()),
            "package_cache_path": str(PACKAGE_CACHE),
            "font_paths": [str(FONTS)],
            "ignore_system_fonts": True,
        }
        try:
            return run(path, arguments)
        except Exception as e:
            raise Refused(str(e).replace(str(path), "map.typ")) from e


def compile_svg(body: str, past: bool = False, files: dict[str, bytes] | None = None) -> str:
    """The map's SVG (notosaurus-atlas-history's map when `past`), `files` beside it (by their
    names); Refused when Typst refuses it (its message)."""
    svg = _with_map(body, past, lambda path, arguments: typst.compile(path, format="svg", **arguments), files)
    assert isinstance(svg, bytes)
    return svg.decode("utf-8")


def query(body: str, label: str, past: bool = False):
    """What `typst query` finds of a map's `label` (a metadata's value), read back: a list, each
    map's."""
    return json.loads(
        _with_map(body, past, lambda path, arguments: typst.query(path, label, field="value", **arguments))
    )


def compile_document(
    path: Path, format: str = "svg", ppi: float | None = None, root: Path | None = None
) -> bytes | list[bytes]:
    """A document of one's own compiled as its reader would (an example of the gallery, the
    manual: docs.py), its `@preview/notosaurus-atlas…` imports the checkout's packages, in
    DejaVu Sans and Typst's own fonts only; Refused when Typst refuses it. A PNG of several
    pages: one each. `root`: the folder it reads files from (its own, by default)."""
    try:
        return typst.compile(
            path,
            format=format,
            ppi=ppi,
            root=str(root or path.parent),
            package_path=str(packages()),
            package_cache_path=str(PACKAGE_CACHE),
            font_paths=[str(FONTS)],
            ignore_system_fonts=True,
        )
    except Exception as e:
        raise Refused(f"{path.name}: {e}") from e


def to_png(svg: str) -> bytes:
    """The map as a PNG on white, 800 pixels wide (its size in points read as pixels: resvg
    takes no unit)."""
    import resvg_py

    svg = re.sub(r'(<svg[^>]*?(?:width|height)="[\d.]+)pt"', r'\1"', svg, count=1)
    svg = re.sub(r'(<svg[^>]*?(?:width|height)="[\d.]+)pt"', r'\1"', svg, count=1)
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, background="#ffffff", width=800))


def internals(body: str, past: bool = False):
    """What `body` (Typst ending in `#metadata(…) <found>`) finds with the packages' internals
    (internal.typ and the files it imports: the functions lib.typ never exports), the present's
    and, when `past`, the history's too; its files read by their path from the packages' folder
    ("preview/…")."""
    import uuid

    folder = packages()
    imports = f'#import "preview/{PRESENT}/{VERSION}/internal.typ": *\n'
    if past:
        imports += f'#import "preview/{PAST}/{VERSION}/internal.typ": *\n'
    path = folder / f"query-{uuid.uuid4().hex}.typ"
    path.write_text(imports + body.strip() + "\n", encoding="utf-8")
    try:
        found = typst.query(path, "<found>", field="value", one=True, root=str(folder), package_path=str(folder))
    except Exception as e:
        raise Refused(str(e)) from e
    finally:
        path.unlink()
    return json.loads(found)


def _points(flat: list) -> list:
    """A ring or a line as shipped (tools/atlas.py's delta), its points again; its points already
    (the two Berlins' rings as the map keeps them) as they are."""
    if flat and isinstance(flat[0], list):
        return flat
    out, x, y = [], 0, 0
    for i in range(0, len(flat), 2):
        x, y = x + flat[i], y + flat[i + 1]
        out.append([x, y])
    return out


def unpacked(data, outlines: bool = False):
    """Data whose rings ("r") and lines ("l") are stored by delta (the packages' files, and the
    map as it keeps them: data.typ, the geometry plugin reading them back), their points again;
    `outlines`: rings by code (coarse.cbor)."""
    if outlines:
        return {code: [_points(r) for r in rings] for code, rings in data.items()}
    if isinstance(data, dict):
        return {
            k: [_points(p) for p in v] if k in ("r", "l") and isinstance(v, list) else unpacked(v)
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [unpacked(v) for v in data]
    return data


def polygons(rings: list, scale: int = 100) -> list:
    """An outline's rings (in hundredths of a degree, as read_data gives them) as shapely
    polygons in degrees, each made valid; a ring of fewer than three points left out."""
    import shapely

    return [shapely.make_valid(shapely.Polygon([(x / scale, y / scale) for x, y in r])) for r in rings if len(r) >= 3]


def land(rings: list, scale: int = 100):
    """An outline's land: its rings' polygons (`polygons`) joined, in degrees."""
    import shapely

    return shapely.union_all(polygons(rings, scale))


def arced(flat: list, items: list) -> list:
    """Places whose rings are stored in arcs (tools/atlas.py's arced), each ring its points
    again, as data.typ's `arced` reads them: the arcs' points (by delta, from one arc to
    the next), each ring its arcs' points (~i: arc i backwards), each arc's first once, its
    last (the ring's first again) left out; their lines ("l", a past state's) by delta."""
    arcs, x, y = [], 0, 0
    for arc in flat:
        points = []
        for i in range(0, len(arc), 2):
            x, y = x + arc[i], y + arc[i + 1]
            points.append([x, y])
        arcs.append(points)

    def ring(refs: list) -> list:
        points: list = []
        for i in refs:
            arc = arcs[i] if i >= 0 else arcs[~i][::-1]
            points += arc[1:] if points else arc
        return points[:-1]

    def read(item: dict) -> dict:
        lines = {"l": [_points(line) for line in item["l"]]} if "l" in item else {}
        return item | ({"r": [ring(r) for r in item["r"]]} if "r" in item else {}) | lines

    return [read(item) for item in items]


def with_rings(path: Path, data):
    """A past layer (borders/<year>.cbor, its coarse outlines' <year>-coarse.cbor) its rings put
    back from its period's table (tools/atlas.py's shared_rings), as the history's `layer` and
    `coarse` give it to the present's map (a layer's rings in arcs, its table's "arcs" with
    it); any other file as it is."""
    if path.parent.name != "borders" or not isinstance(data, dict) or "rings" not in data:
        return data
    table = cbor2.loads((path.parent / f"{data['rings']}.cbor").read_bytes())
    if path.stem.endswith("-coarse"):
        return {code: [table[i] for i in indices] for code, indices in data["countries"].items()}
    rings = table["rings"]
    states = {code: s | {"r": [rings[i] for i in s["r"]]} if "r" in s else s for code, s in data["countries"].items()}
    return {k: v for k, v in data.items() if k != "rings"} | {"countries": states, "arcs": table["arcs"]}


def _read_arced(data: dict) -> dict:
    """A file whose rings are in arcs ("arcs": a country's regions, its outlines for a regional
    map, a past layer as `with_rings` gives it), its rings read back."""
    flat, data = data["arcs"], {k: v for k, v in data.items() if k != "arcs"}
    if "countries" in data:
        states = arced(flat, list(data["countries"].values()))
        return data | {"countries": dict(zip(data["countries"], states, strict=True))}
    if "outline" not in data:
        # (fine/<code>.cbor: its own rings "r", its units "u" and groups "g", "o" and "h" places)
        places = {k: v if k in ("u", "g") else [{"r": v} if k == "r" else v] for k, v in data.items()}
        read = iter(arced(flat, [p for v in places.values() for p in v]))
        back = {k: [next(read) for _ in v] for k, v in places.items()}
        return {k: v if k in ("u", "g") else v[0]["r"] if k == "r" else v[0] for k, v in back.items()}
    outline, *places = arced(flat, [data["outline"], *data["units"], *data["groups"]])
    count = len(data["units"])
    return data | {"units": places[:count], "groups": places[count:], "outline": outline}


def _with_parts(data: dict) -> dict:
    """A past layer with its two Berlins' rings (tools/atlas_parts.py: "x", ten times finer), and
    West Germany's own there ("y"), put back as data.typ's year-borders does."""
    states = data.get("countries", {})
    exact = {
        code: [[[x / 10, y / 10] for x, y in _points(ring)] for ring in s["x"]]
        for code, s in states.items()
        if "x" in s
    }
    for code, s in states.items():
        if code in exact or "y" in s:
            s["r"] = s["r"] + exact.get(code, []) + [r for part in s.get("y", []) for r in exact[part]]
    return data


def read_data(path: Path):
    """A package's data file, its outlines read back as points (as lib.typ reads them); icons.json
    (the package's own, committed) as JSON."""
    raw = path.read_bytes()
    data = with_rings(path, json.loads(raw) if path.suffix == ".json" else cbor2.loads(raw))
    if path.name in ("ways.cbor", "names.cbor", "history.cbor", "icons.json"):
        return data
    if isinstance(data, dict) and "arcs" in data:
        return _with_parts(_read_arced(data))
    return unpacked(data, outlines=path.name.endswith("coarse.cbor"))
