"""The map's own icons (notosaurus-atlas's `icon-set: auto`): a few of Maki's (Mapbox, CC0 1.0), the
ones school maps of geography and history show, at a fixed version, each by the English words
a lesson names it by. Writes packages/notosaurus-atlas/icons.json (each icon's outline, as
Maki draws it in its 15 × 15 box, and the words naming it) and LICENSE-Maki (Maki's licence,
shipped with the package as it asks nothing but is kept with the work); run again to change
the list (then commit what it wrote).

  .venv/bin/python tools/icons.py [folder]   # folder: where Maki's SVGs are, else downloaded

Without a folder, Maki's files are kept as tools/atlas.py keeps its sources (the machine's
sources folder, the release `sources` first: tools/atlas_sources.py), what it read written to
dist/sources-icons.json for tools/atlas_sources.py publish.
"""

import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "packages" / "notosaurus-atlas"
MAKI = "v8.0.1"  # Maki's release
SOURCE = f"https://raw.githubusercontent.com/mapbox/maki/{MAKI}/"

# Each icon: Maki's name, then the other words a lesson names it by (English, lower case)
ICONS = {
    "airport": ("airport", "aerodrome"),
    "airfield": ("airfield", "air base"),
    "harbor": ("harbor", "harbour", "port", "seaport"),
    "ferry": ("ferry",),
    "rail": ("rail", "railway", "railroad", "train", "station"),
    "bridge": ("bridge",),
    "tunnel": ("tunnel",),
    "fuel": ("fuel", "oil", "petrol", "refinery", "oil well"),
    "industry": ("industry", "factory", "plant", "works", "mine"),
    "communications-tower": ("communications tower", "antenna", "transmitter"),
    "dam": ("dam", "reservoir"),
    "watermill": ("watermill", "mill"),
    "windmill": ("windmill", "wind farm"),
    "farm": ("farm", "agriculture", "silo"),
    "logging": ("logging", "timber", "forestry"),
    "castle": ("castle", "fortress", "fort", "citadel"),
    "monument": ("monument", "memorial", "obelisk"),
    "historic": ("historic", "historic site", "site"),
    "landmark": ("landmark", "palace", "temple ruins"),
    "museum": ("museum",),
    "cross": ("cross", "battle", "battlefield"),
    "danger": ("danger", "disaster", "catastrophe"),
    "embassy": ("embassy", "consulate"),
    "town-hall": ("town hall", "government", "parliament"),
    "prison": ("prison", "camp", "concentration camp"),
    "place-of-worship": ("place of worship", "religious site", "shrine"),
    "religious-christian": ("religious christian", "church", "cathedral", "abbey", "monastery"),
    "religious-muslim": ("religious muslim", "mosque"),
    "religious-jewish": ("religious jewish", "synagogue"),
    "religious-buddhist": ("religious buddhist", "buddhist temple", "pagoda"),
    "college": ("college", "university"),
    "school": ("school",),
    "hospital": ("hospital",),
    "volcano": ("volcano",),
    "mountain": ("mountain", "peak", "summit"),
    "natural": ("natural", "nature reserve"),
    "park": ("park", "national park", "forest"),
    "beach": ("beach", "seaside resort", "tourism"),
    "waterfall": ("waterfall",),
    "wetland": ("wetland", "marsh", "swamp"),
    "lighthouse": ("lighthouse",),
    "city": ("city",),
    "town": ("town",),
    "village": ("village",),
    "star": ("star", "capital"),
}


def download(name: str) -> bytes:
    request = urllib.request.Request(SOURCE + name, headers={"User-Agent": "notosaurus-atlas (tools/icons.py)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def outline(svg: bytes) -> str:
    """An icon's outline: its paths' data, one path (Maki's are one colour, in a 15 × 15 box),
    its numbers to two decimals and its spaces single."""
    tree = ElementTree.fromstring(svg)
    assert tree.get("viewBox") == "0 0 15 15", tree.get("viewBox")
    paths = [p.get("d", "") for p in tree.iter("{http://www.w3.org/2000/svg}path")]
    if not paths or len(list(tree.iter())) != len(paths) + 1:
        raise ValueError("an icon of Maki's is one or more paths, nothing else")
    data = " ".join(paths)
    data = re.sub(r"-?\d*\.\d+", lambda m: f"{float(m.group()):.2f}".rstrip("0").rstrip("."), data)
    return re.sub(r"\s+", " ", data).strip()


def main(folder: Path | None = None) -> None:
    sys.path.insert(0, str(ROOT / "tools"))
    from atlas_download import sources_for

    sources = sources_for(folder)

    def fetch(name: str) -> bytes:
        # (kept by the name Maki gives it, its folder's: icons/<icon>.svg)
        return sources.get(name.replace("/", "-") if sources.keyed else name, SOURCE + name, lambda: download(name))

    with ThreadPoolExecutor() as pool:
        svgs = dict(zip(ICONS, pool.map(lambda n: fetch(f"icons/{n}.svg"), ICONS), strict=True))
        licence = fetch("LICENSE.txt")
    words: dict[str, str] = {}
    for name, said in ICONS.items():
        for word in said:
            if word in words:
                raise ValueError(f"{word!r} names two icons: {words[word]} and {name}")
            words[word] = name
    data = {"maki": MAKI.removeprefix("v"), "icons": {n: outline(svg) for n, svg in svgs.items()}, "words": words}
    (PACKAGE / "icons.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    (PACKAGE / "LICENSE-Maki").write_bytes(licence)
    print(f"{len(ICONS)} icons, {len(words)} words: {PACKAGE.relative_to(ROOT)}/icons.json")
    (ROOT / "dist").mkdir(exist_ok=True)
    sources.write_used(ROOT / "dist" / "sources-icons.json")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
