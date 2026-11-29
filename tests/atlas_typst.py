"""What the tests draw maps with: the package as Typst reads it (preview/<name>/<version>/),
its data from a built archive, its map function the checkout's lib.typ (a change of the
function tried on the data as it is), unpacked once a process in a folder of its own.

The archive: $ATLAS_ARCHIVE, else dist/<name>-<version>.tar.gz (tools/atlas.py's), else the
newest in dist/ (a release's, downloaded: `gh release download --repo
cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist`, as CI does).

A map is drawn as Notosaurus draws it (its figures' "map" family): on a page as large as the map,
in DejaVu Sans (tests/fonts/), no other font, nothing downloaded."""

import atexit
import functools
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
_META = tomllib.loads((ROOT / "typst.toml").read_text(encoding="utf-8"))["package"]
NAME, VERSION = _META["name"], _META["version"]
PREAMBLE = (
    '#set text(font: "DejaVu Sans")\n'
    "#set page(width: auto, height: auto, margin: 6pt)\n"
    f'#import "@preview/{NAME}:{VERSION}": map\n'
)


class Refused(Exception):
    """Typst refused the map (the map function's panic, or a mistake): its message."""


def archive() -> Path:
    """The built archive the data is read from."""
    if os.environ.get("ATLAS_ARCHIVE"):
        return Path(os.environ["ATLAS_ARCHIVE"])
    dist = ROOT / "dist"
    own = dist / f"{NAME}-{VERSION}.tar.gz"
    if own.is_file():
        return own
    built = sorted(dist.glob(f"{NAME}-*.tar.gz"), key=lambda p: tuple(map(int, p.name[len(NAME) + 1 : -7].split("."))))
    if not built:
        raise FileNotFoundError(
            "No built atlas: run tools/atlas.py, or download a release's archive into dist/ "
            "(gh release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist)"
        )
    return built[-1]


@functools.cache
def packages() -> Path:
    """The packages' folder Typst reads: the archive unpacked, the checkout's lib.typ in it."""
    folder = Path(tempfile.mkdtemp(prefix="notosaurus-atlas-tests-"))
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    package = folder / "preview" / NAME / VERSION
    with tarfile.open(archive(), mode="r:gz") as tar:
        tar.extractall(package, filter="data")
    shutil.copy(ROOT / "lib.typ", package / "lib.typ")
    return folder


def atlas_folder() -> Path:
    """The package as Typst reads it (unpacked)."""
    return packages() / "preview" / NAME / VERSION


def compile_svg(body: str) -> str:
    """The map's SVG; Refused when Typst refuses it (its message)."""
    with tempfile.TemporaryDirectory(prefix="notosaurus-atlas-map-") as tmp:
        path = Path(tmp) / "map.typ"
        path.write_text(PREAMBLE + body.strip() + "\n", encoding="utf-8")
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


def to_png(svg: str) -> bytes:
    """The map as a PNG on white, 800 pixels wide (its size in points read as pixels: resvg
    takes no unit)."""
    import resvg_py

    svg = re.sub(r'(<svg[^>]*?(?:width|height)="[\d.]+)pt"', r'\1"', svg, count=1)
    svg = re.sub(r'(<svg[^>]*?(?:width|height)="[\d.]+)pt"', r'\1"', svg, count=1)
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, background="#ffffff", width=800))
