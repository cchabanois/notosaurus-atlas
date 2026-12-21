"""The packages' documentation: their examples' images and the documentation site.

Each package's examples are packages/<name>/examples/<example>.typ, a document each as its
reader writes it (`#import "@preview/<name>:<version>": map`), its first line a comment saying
what it shows. They are compiled as the tests compile maps (tests/atlas_typst.py: the
checkout's packages, the data of dist/'s archives, Typst's own fonts and DejaVu Sans only).

  python tools/docs.py images         # each example's PNG beside it (the READMEs show them)
  python tools/docs.py manual <package> <pdf>  # a package's manual (MANUALS), its maps drawn as it compiles
  python tools/docs.py site <folder>  # the site GitHub Pages serves: index, gallery, live demo, the manuals

The gallery shows today's maps by region of the world: the packages' examples (their region in
EXAMPLE_REGIONS) and docs/gallery/<region>/<map>.typ, maps of its own (drawn as the site is
built, never committed as images: they are no package's), then the past's: notosaurus-atlas-history's
examples and docs/gallery/past/<map>.typ.

The images are made here, never by hand: run `images` again after a change to an example or to
a lib.typ, and commit them. The site's images are made again each time it is built."""

import html
import json
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from atlas_typst import FOLDERS, PAST, PRESENT, VERSION, archive, compile_document, packages  # noqa: E402

REPOSITORY = "https://github.com/cchabanois/notosaurus-atlas"
PPI = 200  # an 8 cm map some 630 pixels wide: sharp on a README, light enough to commit


# The gallery's order (the simplest first); an example not listed comes after, by name
ORDER = (
    "france", "france-regions", "us-regions", "italy-reliefs-waters", "france-elevation", "deutschland",
    "european-union", "two-languages", "megacities", "france-ports-industry", "flags", "vasco-da-gama", "oil-flows",
    "arctic", "france-overseas", "france-zoom",
    "europe-1815", "africa-1900", "europe-1914", "germany-1946", "europe-1960",
)  # fmt: skip


# The gallery's regions, in its order: (folder in docs/gallery, heading)
REGIONS = (
    ("world", "The world and its oceans"),
    ("europe", "Europe"),
    ("africa", "Africa"),
    ("asia", "Asia and the Middle East"),
    ("americas", "The Americas"),
    ("oceania", "Oceania and the poles"),
)
# The region of each of notosaurus-atlas's examples in the gallery
EXAMPLE_REGIONS = {
    "france": "europe", "france-regions": "europe", "italy-reliefs-waters": "europe", "france-elevation": "europe",
    "deutschland": "europe", "european-union": "europe", "two-languages": "europe", "france-ports-industry": "europe",
    "flags": "europe", "france-overseas": "europe", "france-zoom": "europe", "us-regions": "americas",
    "megacities": "americas", "vasco-da-gama": "world", "oil-flows": "world", "arctic": "oceania",
}  # fmt: skip
GALLERY = ROOT / "docs" / "gallery"
# The past's maps of the gallery's own (notosaurus-atlas-history), after its examples
PAST_FOLDER, PAST_HEADING = "past", "Past years: notosaurus-atlas-history"
# The live demo (docs/demo.html): Typst in the browser by typst.ts, its version pinned in
# tools/demo/package.json (0.7.0: Typst 0.14, the least the packages draw with, their typst.toml's
# `compiler`); its script, WebAssembly and fonts built there (npm run build), served by the site
DEMO = ROOT / "docs" / "demo.html"
DEMO_BUILD = ROOT / "tools" / "demo" / "dist"


def gallery_maps(region: str | None = None) -> list[Path]:
    """The gallery's own maps (docs/gallery/<region>/, the past's in PAST_FOLDER), a region's or
    all, by name."""
    regions = (region,) if region else (*(r for r, _ in REGIONS), PAST_FOLDER)
    return [p for r in regions for p in sorted((GALLERY / r).glob("*.typ"))]


def examples(package: str | None = None) -> list[Path]:
    """The examples, the present's first, each package's in the gallery's order."""
    names = (package,) if package else (PRESENT, PAST)
    rank = lambda p: (ORDER.index(p.stem) if p.stem in ORDER else len(ORDER), p.stem)  # noqa: E731
    return [p for name in names for p in sorted((FOLDERS[name] / "examples").glob("*.typ"), key=rank)]


def title(example: Path) -> str:
    """What an example shows: its first line's comment."""
    first = example.read_text(encoding="utf-8").splitlines()[0]
    if not first.startswith("// "):
        raise ValueError(f"{example.name}: its first line is a comment saying what it shows")
    return first.removeprefix("// ")


def render(example: Path) -> bytes:
    png = compile_document(example, format="png", ppi=PPI)
    if isinstance(png, list):
        raise ValueError(f"{example.name}: one page, not {len(png)}")
    return png


def render_all(found: list[Path]) -> list[bytes]:
    packages()  # (unpacked once, before the threads)
    with ThreadPoolExecutor() as pool:
        return list(pool.map(render, found))


def images() -> None:
    found = examples()
    for example, png in zip(found, render_all(found), strict=True):
        example.with_suffix(".png").write_bytes(png)
        print(example.relative_to(ROOT).with_suffix(".png"))
    for png in (p for name in (PRESENT, PAST) for p in (FOLDERS[name] / "examples").glob("*.png")):
        if not png.with_suffix(".typ").is_file():
            png.unlink()
            print(f"{png.relative_to(ROOT)}: removed (no example)")


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<header>
<a class="home" href="index.html">notosaurus-atlas</a>
<nav><a href="index.html">Home</a><a href="gallery.html">Gallery</a><a href="demo.html">Live demo</a>
{manual}<a href="{repository}">GitHub</a></nav>
</header>
<main>
{body}
</main>
<footer>notosaurus-atlas {version}: code under the MIT License; data from Natural Earth (public domain),
Unicode CLDR (Unicode License v3), Wikidata (CC0) and OpenHistoricalMap (map data courtesy of the
OpenHistoricalMap project, in the public domain unless otherwise noted: parts CC BY, credited):
<a href="{repository}#licences">licences</a>.</footer>
<script>
for (const button of document.querySelectorAll("button.copy")) {{
  button.addEventListener("click", async () => {{
    const code = button.parentElement.querySelector("code").textContent;
    try {{
      await navigator.clipboard.writeText(code);
      button.textContent = "Copied";
    }} catch {{
      button.textContent = "Select and copy";
    }}
    setTimeout(() => (button.textContent = "Copy"), 1500);
  }});
}}
</script>
</body>
</html>
"""

INDEX = """<h1>notosaurus-atlas</h1>
<p class="lead">A ready-made school atlas for <a href="https://typst.app">Typst</a>: one function,
<code>map()</code>, draws a geographic map from names only. You never give an outline, a coordinate
or a position: the atlas has the places, the map frames them, colours them, places their names
and draws its legend.</p>
<p><a class="button" href="demo.html">Try the live demo →</a> <span class="muted">Typst in your
browser: edit a map and see it drawn.</span></p>
<div class="cards">
<a class="card" href="gallery.html#{first}"><img src="images/{first}.png" alt="{first_title}"></a>
<a class="card" href="gallery.html#{second}"><img src="images/{second}.png" alt="{second_title}"></a>
<a class="card" href="gallery.html#{third}"><img src="images/{third}.png" alt="{third_title}"></a>
</div>
<h2>Two packages</h2>
<ul>
<li><a href="{repository}/tree/main/packages/notosaurus-atlas"><strong>notosaurus-atlas</strong></a>:
today's world. Countries, cities, regions, rivers, reliefs and waters by their names in English,
French, German, Spanish, Italian or Portuguese; groups with a legend, values, sea routes, flows,
polar views, insets for far lands.</li>
<li><a href="{repository}/tree/main/packages/notosaurus-atlas-history"><strong>notosaurus-atlas-history</strong></a>:
the same map with the borders of a past year, 1815 to 1991.</li>
</ul>
<h2>Install</h2>
<p>notosaurus-atlas is on Typst Universe: importing it is enough, Typst downloads it.
notosaurus-atlas-history is not on Typst Universe yet: download its archive from the
<a href="{repository}/releases/latest">latest release</a> and unpack it as a local package (to use
them offline, notosaurus-atlas's archive too), in
<code>{{data-dir}}/typst/packages/preview/&lt;name&gt;/{version}/</code> (on Linux
<code>~/.local/share/typst/packages/preview/</code>; see
<a href="https://github.com/typst/packages#local-packages">Typst's local packages</a> for other
systems). notosaurus-atlas, which it imports, Typst downloads.</p>
<pre><code>mkdir -p ~/.local/share/typst/packages/preview/notosaurus-atlas-history/{version}
tar -xzf notosaurus-atlas-history-{version}.tar.gz \\
    -C ~/.local/share/typst/packages/preview/notosaurus-atlas-history/{version}</code></pre>
<h2>Start</h2>
<div class="code"><button class="copy" type="button">Copy</button><pre><code>{start}</code></pre></div>
<p>Then see the <a href="gallery.html">gallery</a>{manual_line}, and each package's README:
<a href="{repository}/tree/main/packages/notosaurus-atlas#readme">notosaurus-atlas</a>,
<a href="{repository}/tree/main/packages/notosaurus-atlas-history#readme">notosaurus-atlas-history</a>.</p>
<p>Made for <a href="https://github.com/cchabanois/notosaurus">Notosaurus</a>, which turns a lesson
into flashcards: its AI writes a figure's names, this atlas draws the map. It works in any Typst
document.</p>
"""


LIMITS = """
<h2 id="limits">Known limitations</h2>
<ul>
<li>Rivers come from Natural Earth: its world layer and its European, North American and Australian
ones. Some long rivers elsewhere are in none of them (the Iguazu, the Draa, Siberia's Ket and Om).</li>
<li>A river's name in a language comes from Natural Earth or Wikidata; where neither has it, the
map writes its English name.</li>
<li>Two rivers of one name (the Trinity of Texas and of California): the map takes the largest
near the countries shown: show the country of the one meant.</li>
<li>Countries' usual names are Unicode CLDR's: "Congo - Kinshasa" in English.</li>
</ul>
"""

# Each package's manual (their style docs/manual-style.typ): notosaurus-atlas's teaches the map,
# notosaurus-atlas-history's what the past adds to it; and the site's name for its PDF
MANUALS = {PRESENT: ROOT / "docs" / "manual.typ", PAST: ROOT / "docs" / "manual-history.typ"}
MANUAL_PDFS = {PRESENT: "manual.pdf", PAST: "manual-history.pdf"}


def manual(package: str, pdf: Path) -> None:
    """A package's manual as a PDF (its examples' maps drawn as it compiles; it reads nothing
    outside the repository)."""
    pdf.parent.mkdir(parents=True, exist_ok=True)
    out = compile_document(MANUALS[package], format="pdf", root=ROOT)
    assert isinstance(out, bytes)
    pdf.write_bytes(out)


def gallery_regions() -> list[tuple[str, str, list[Path]]]:
    """The gallery's maps by region: today's world (the examples first, then the gallery's own),
    then the past's (notosaurus-atlas-history's examples, then the gallery's own)."""
    first = lambda region: [e for e in examples(PRESENT) if EXAMPLE_REGIONS.get(e.stem) == region]  # noqa: E731
    today = [(region, heading, first(region) + gallery_maps(region)) for region, heading in REGIONS]
    return [*today, (PAST_FOLDER, PAST_HEADING, examples(PAST) + gallery_maps(PAST_FOLDER))]


# The packages of others an example may import beside the atlas, at their version: an example
# of the atlas with them (flagada's flags as a point's icons, `icon-set`). Downloaded by Typst
# from Typst Universe when drawn; the live demo, which mounts the atlas alone, leaves them out
OTHERS = {"flagada": "1.0.1"}


def others(example: Path) -> list[tuple[str, str]]:
    """The packages of others an example imports (OTHERS'), as (name, version)."""
    imports = re.findall(r'#import "@preview/([a-z-]+):([0-9.]+)"', example.read_text(encoding="utf-8"))
    return [(name, version) for name, version in imports if name not in (PRESENT, PAST)]


def demo_maps() -> list[dict]:
    """The live demo's maps to start from: the gallery's, by region (each its id, title and
    document), as maps.json gives them; those importing a package of another's left out (the
    demo mounts the atlas alone)."""
    one = lambda e: {"id": e.stem, "title": title(e), "code": e.read_text(encoding="utf-8")}  # noqa: E731
    regions = gallery_regions()
    return [{"heading": heading, "maps": [one(e) for e in found if not others(e)]} for _, heading, found in regions]


def demo_parameters() -> dict:
    """map's parameters as notosaurus-atlas's README tables them, for the live demo's editor
    (params.json): the table's paragraph (`intro`, whole, on one line) and its rows (each its
    names, what it takes, what it draws, their `code` kept), notosaurus-atlas-history's `year`
    after them, its keys of a parameter's in that parameter's row (`past`: past_keys)."""
    readme = (ROOT / "packages" / PRESENT / "README.md").read_text(encoding="utf-8")
    section = readme.split("\n## Parameters\n", 1)[1].split("\n## ", 1)[0]
    lines = [line.strip() for line in section.strip().splitlines()]
    rows = []
    for line in lines:
        if not line.startswith("| `"):
            continue
        names, takes, draws = (cell.strip() for cell in line.strip("|").split(" | "))
        rows.append({"names": re.findall(r"`([a-z][a-z-]*)`", names), "takes": takes, "draws": draws})
    for param, keys in past_keys().items():
        next(row for row in rows if param in row["names"])["past"] = keys
    intro = " ".join(section.strip().split("\n\n", 1)[0].split())
    return {"intro": intro, "rows": [*rows, past_year()]}


def past_keys() -> dict[str, dict[str, dict]]:
    """The keys notosaurus-atlas-history's map adds to a parameter's dictionaries, as its README
    says them ("A group's `empire: "France"` holds …"): by parameter, each key's row of
    params.json (its value, what it holds, its package)."""
    readme = " ".join((ROOT / "packages" / PAST / "README.md").read_text(encoding="utf-8").split())
    found: dict[str, dict[str, dict]] = {}
    for item, key, value, holds in re.findall(r"A ([a-z]+)'s `([a-z]+): ([^`]+)` holds (.+?)\.\s", readme):
        row = {"names": [key], "takes": f"`{key}: {value}`", "draws": holds, "package": PAST}
        found.setdefault(item + "s", {})[key] = row
    return found


def past_year() -> dict:
    """notosaurus-atlas-history's `year`, a row of params.json as its README says it (what `year`
    takes in "## The years", what it draws in its opening), its package named (`package`)."""
    readme = " ".join((ROOT / "packages" / PAST / "README.md").read_text(encoding="utf-8").split())
    said = lambda verb: re.search(rf"`year` {verb} (.+?)\.\s", readme)[1]  # noqa: E731
    return {"names": ["year"], "takes": said("takes"), "draws": said("draws"), "package": PAST}


def site(folder: Path) -> None:
    """The documentation site in `folder` (made anew): index.html, gallery.html, demo.html (its
    maps.json, params.json, the packages' archives it mounts), style.css, images/ (every
    example's), manual.pdf and manual-history.pdf (MANUAL_PDFS)."""
    if folder.exists():
        shutil.rmtree(folder)
    (folder / "images").mkdir(parents=True)
    shutil.copy(ROOT / "docs" / "style.css", folder / "style.css")
    found = examples() + gallery_maps()
    for example, png in zip(found, render_all(found), strict=True):
        (folder / "images" / f"{example.stem}.png").write_bytes(png)
    for package, name in MANUAL_PDFS.items():
        manual(package, folder / name)
    # The live demo: its page, its maps, the archives of both packages it mounts (the ones the
    # site's maps are drawn with)
    for name in (PRESENT, PAST):
        built = archive(name)
        if built is None or not built.name.endswith(f"-{VERSION}.tar.gz"):
            raise SystemExit(f"No {name}-{VERSION}.tar.gz for the live demo: python tools/atlas.py")
        shutil.copy(built, folder / built.name)
    (folder / "maps.json").write_text(json.dumps(demo_maps(), ensure_ascii=False), encoding="utf-8")
    (folder / "params.json").write_text(json.dumps(demo_parameters(), ensure_ascii=False), encoding="utf-8")
    (folder / "demo.html").write_text(
        DEMO.read_text(encoding="utf-8").replace("__VERSION__", VERSION), encoding="utf-8"
    )
    # (its script, typst.ts's WebAssembly and its fonts: tools/demo's build, the site's own)
    if not (DEMO_BUILD / "demo.js").is_file():
        raise SystemExit(
            "No tools/demo/dist for the live demo: npm ci --prefix tools/demo && npm run build --prefix tools/demo"
        )
    shutil.copytree(DEMO_BUILD, folder / "demo")
    nav = '<a href="manual.pdf">Manual (PDF)</a><a href="manual-history.pdf">History manual (PDF)</a>'

    def page(name: str, heading: str, body: str) -> None:
        text = PAGE.format(title=heading, manual=nav, repository=REPOSITORY, body=body, version=VERSION)
        (folder / name).write_text(text, encoding="utf-8")

    def code(text: str) -> str:
        button = '<button class="copy" type="button">Copy</button>'
        return f'<div class="code">{button}<pre><code>{html.escape(text)}</code></pre></div>'

    first, second, third = (p for p in found if p.stem in ("france", "vasco-da-gama", "europe-1914"))
    start = (FOLDERS[PRESENT] / "examples" / "france.typ").read_text(encoding="utf-8")
    page(
        "index.html",
        "notosaurus-atlas",
        INDEX.format(
            repository=REPOSITORY,
            version=VERSION,
            first=first.stem,
            first_title=html.escape(title(first)),
            second=second.stem,
            second_title=html.escape(title(second)),
            third=third.stem,
            third_title=html.escape(title(third)),
            start=html.escape(start),
            manual_line=(
                ', the manuals (PDF) of <a href="manual.pdf">notosaurus-atlas</a> and of '
                '<a href="manual-history.pdf">notosaurus-atlas-history</a>'
            ),
        ),
    )

    def item(example: Path) -> str:
        source = example.read_text(encoding="utf-8")
        return (
            f'<section class="example" id="{example.stem}">\n'
            f'<h3><a href="#{example.stem}">{html.escape(title(example))}</a></h3>\n'
            f'<img src="images/{example.stem}.png" alt="{html.escape(title(example))}" loading="lazy">\n'
            f"{code(source)}\n</section>"
        )

    regions = gallery_regions()
    contents = " · ".join(f'<a href="#{region}">{html.escape(heading)}</a>' for region, heading, _ in regions)
    sections = [
        f'<h2 id="{region}">{html.escape(heading)}</h2>\n' + "\n".join(item(e) for e in found)
        for region, heading, found in regions
    ]
    intro = (
        "<h1>Gallery</h1>\n<p>Each map with the whole document that draws it, compiled from the "
        f'<a href="{REPOSITORY}/tree/main/packages">packages\' examples</a> and the '
        f'<a href="{REPOSITORY}/tree/main/docs/gallery">gallery\'s maps</a> each time this site is built. '
        "Most are in English; a few show the labels in the document's language (French, German, "
        f'Spanish).</p>\n<nav class="regions">{contents}</nav>'
    )
    page("gallery.html", "Gallery · notosaurus-atlas", intro + "\n" + "\n".join(sections) + LIMITS)


def main(argv: list[str]) -> None:
    if argv[:1] == ["images"] and len(argv) == 1:
        images()
    elif argv[:1] == ["manual"] and len(argv) == 3 and argv[1] in MANUALS:
        manual(argv[1], Path(argv[2]))
    elif argv[:1] == ["site"] and len(argv) == 2:
        site(Path(argv[1]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
