"""What the tests draw maps with: the two packages as Typst reads them (preview/<name>/<version>/),
their data from built archives, their lib.typ the checkout's (a change of a function tried on
the data as it is), the checkout's typst.toml (its version) too, unpacked once a process in a
folder of their own.

The archives: in $ATLAS_DIST, else dist/ (tools/atlas.py's, or a release's downloaded: `gh
release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist`, as CI
does), each package's at the checkout's version, else its newest. An atlas of before the split
(0.19.0 and older: one package, the past's borders in it) is split as tools/atlas.py splits it.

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

import typst

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "tests" / "fonts"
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


def _split(combined: dict[str, bytes]) -> tuple[dict[str, bytes], dict[str, bytes]]:
    """An atlas of before the split as the two packages (their data; their own files the
    checkout's): the years and the past states' names out of atlas.json and names.json."""
    atlas = json.loads(combined["atlas.json"])
    names = json.loads(combined["names.json"])
    text = lambda data: json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()  # noqa: E731
    present = {n: d for n, d in combined.items() if n.endswith(".json") and not n.startswith("borders/")}
    present["atlas.json"] = text({k: v for k, v in atlas.items() if k != "years"})
    present["names.json"] = text({"regions": names["regions"]})
    past = {n: d for n, d in combined.items() if n.startswith("borders/")}
    past["history.json"] = text({"years": atlas["years"], "states": names["states"]})
    return present, past


def data() -> dict[str, dict[str, bytes]]:
    """Each package's data files, by their names."""
    present, past = archive(PRESENT), archive(PAST)
    if present is None:
        raise FileNotFoundError(
            "No built atlas: run tools/atlas.py, or download a release's archives into dist/ "
            "(gh release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist)"
        )
    files = _files(present)
    if any(n.startswith("borders/") for n in files):  # (before the split: one package)
        return dict(zip((PRESENT, PAST), _split(files), strict=True))
    if past is None:
        raise FileNotFoundError(f"No built {PAST} beside {present.name}: run tools/atlas.py")
    keep = lambda files: {n: d for n, d in files.items() if n.endswith(".json")}  # noqa: E731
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


def atlas_folder(name: str = PRESENT) -> Path:
    """A package as Typst reads it (unpacked)."""
    return packages() / "preview" / name / VERSION


def compile_svg(body: str, past: bool = False) -> str:
    """The map's SVG (notosaurus-atlas-history's map when `past`); Refused when Typst refuses it
    (its message)."""
    with tempfile.TemporaryDirectory(prefix="notosaurus-atlas-map-") as tmp:
        path = Path(tmp) / "map.typ"
        path.write_text(preamble(PAST if past else PRESENT) + body.strip() + "\n", encoding="utf-8")
        try:
            svg = typst.compile(
                path,
                format="svg",
                root=tmp,
                package_path=str(packages()),
                package_cache_path=tmp,
                font_paths=[str(FONTS)],
                ignore_system_fonts=True,
            )
        except Exception as e:
            raise Refused(str(e).replace(str(path), "map.typ")) from e
    assert isinstance(svg, bytes)
    return svg.decode("utf-8")


def compile_document(
    path: Path, format: str = "svg", ppi: float | None = None, root: Path | None = None
) -> bytes | list[bytes]:
    """A document of one's own compiled as its reader would (an example of the gallery, the
    manual: docs.py), its `@preview/notosaurus-atlas…` imports the checkout's packages, in
    DejaVu Sans and Typst's own fonts only; Refused when Typst refuses it. A PNG of several
    pages: one each. `root`: the folder it reads files from (its own, by default)."""
    with tempfile.TemporaryDirectory(prefix="notosaurus-atlas-document-") as tmp:
        try:
            return typst.compile(
                path,
                format=format,
                ppi=ppi,
                root=str(root or path.parent),
                package_path=str(packages()),
                package_cache_path=tmp,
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
    (internal.typ: the functions lib.typ never exports), the present's and, when `past`, the
    history's too; its files read by their path from the packages' folder ("preview/…")."""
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
    """A ring or a line as shipped (tools/atlas.py's delta), its points again; one of an atlas
    of before the delta (0.23.0's rc.1 and older: its points already), as it is."""
    if flat and isinstance(flat[0], list):
        return flat
    out, x, y = [], 0, 0
    for i in range(0, len(flat), 2):
        x, y = x + flat[i], y + flat[i + 1]
        out.append([x, y])
    return out


def _unpacked(data, outlines: bool = False):
    if outlines:
        return {code: [_points(r) for r in rings] for code, rings in data.items()}
    if isinstance(data, dict):
        return {
            k: [_points(p) for p in v] if k in ("r", "l") and isinstance(v, list) else _unpacked(v)
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [_unpacked(v) for v in data]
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


def with_rings(path: Path, data):
    """A past layer (borders/<year>.json, its coarse outlines' -coarse.json) its rings put back
    from its period's table (tools/atlas.py's shared_rings), as the history's `layer` and
    `coarse` give it to the present's map; a layer of an atlas made before, as it is."""
    if path.parent.name != "borders" or not isinstance(data, dict) or "rings" not in data:
        return data
    rings = json.loads((path.parent / f"{data['rings']}.json").read_text(encoding="utf-8"))
    if path.stem.endswith("-coarse"):
        return {code: [rings[i] for i in indices] for code, indices in data["countries"].items()}
    states = {code: s | {"r": [rings[i] for i in s["r"]]} if "r" in s else s for code, s in data["countries"].items()}
    return {k: v for k, v in data.items() if k != "rings"} | {"countries": states}


def read_data(path: Path):
    """A package's data file, its outlines read back as points (as lib.typ reads them)."""
    data = with_rings(path, json.loads(path.read_text(encoding="utf-8")))
    if path.name in ("ways.json", "names.json", "history.json", "icons.json"):
        return data
    return _unpacked(data, outlines=path.name.endswith("coarse.json"))
