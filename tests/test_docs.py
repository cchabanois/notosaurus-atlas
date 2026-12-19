"""The documentation's examples (packages/<name>/examples/, tools/docs.py): each one a document
as its reader writes it, drawn, its image the one tools/docs.py makes of it."""

import io
import json
import re
import shutil
import subprocess
import sys

import pytest
from atlas_typst import PAST, PRESENT, ROOT, VERSION, Refused, archive, compile_svg
from PIL import Image

sys.path.insert(0, str(ROOT / "tools"))
import docs

EXAMPLES = docs.examples()


def test_each_package_has_examples():
    assert docs.examples(PRESENT) and docs.examples(PAST)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.stem)
def test_an_example_imports_its_package_at_its_version(example):
    """The package an example's folder is, at the packages' version, as its reader imports it:
    raising the version, the examples follow."""
    package = example.parent.parent.name
    imports = re.findall(r'#import "@preview/([a-z-]+):([0-9.]+)"', example.read_text(encoding="utf-8"))
    assert imports[:1] == [(package, VERSION)], f"{example.name}: import @preview/{package}:{VERSION}"
    # (beside it, a package of another's at its version only: docs.OTHERS)
    assert all(docs.OTHERS.get(name) == version for name, version in imports[1:]), imports[1:]
    assert docs.title(example)


def _render(example):
    """An example drawn; one importing a package of another's (docs.OTHERS) that Typst can't
    download (no network, Typst Universe out of reach): skipped, said, never failed."""
    try:
        return docs.render(example)
    except Refused as e:
        if docs.others(example) and re.search(r"(?i)download|network|connect|resolve", str(e)):
            pytest.skip(f"{example.name}: {docs.others(example)} not downloaded ({str(e)[:120]})")
        raise


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.stem)
def test_an_example_is_drawn_as_its_image_shows_it(example):
    """Every example drawn (a refusal fails); its PNG beside it, the one tools/docs.py makes:
    the same bytes on the data it was made with (the release of the packages' version), the
    same size on another's."""
    png = _render(example)
    committed = example.with_suffix(".png")
    assert committed.is_file(), f"no {committed.name}: python tools/docs.py images"
    own = archive(PRESENT)
    if own is not None and own.name.endswith(f"-{VERSION}.tar.gz"):
        assert committed.read_bytes() == png, f"{committed.name} is outdated: python tools/docs.py images"
    else:
        assert Image.open(committed).size == Image.open(io.BytesIO(png)).size


def test_no_image_without_its_example():
    for name in (PRESENT, PAST):
        for png in (ROOT / "packages" / name / "examples").glob("*.png"):
            assert png.with_suffix(".typ").is_file(), f"{png.name}: no example draws it"


def test_the_readmes_show_their_examples():
    """Each README's images are its package's examples' (a relative path: GitHub and Typst
    Universe show it), every one there."""
    for name in (PRESENT, PAST):
        readme = (ROOT / "packages" / name / "README.md").read_text(encoding="utf-8")
        for path in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme):
            assert (ROOT / "packages" / name / path).is_file(), f"{name}'s README: {path}"


MANUALS = {package: path.read_text(encoding="utf-8") for package, path in docs.MANUALS.items()}
# (each manual's refusals: the past's in notosaurus-atlas-history's, drawn with its map)
REFUSALS = [
    (code, message, package == PAST)
    for package, text in MANUALS.items()
    for code, message in re.findall(r"#refusal\(`([^`]+)`, `([^`]+)`\)", text)
]


@pytest.mark.parametrize("package", [PRESENT, PAST])
def test_each_package_has_its_manual_compiled(package, tmp_path):
    """Each package's manual compiles, every map in it drawn (a refusal fails), and imports its
    package alone of the atlas, at the packages' version (notosaurus-atlas's never draws the
    past), beside it a package of another's at its version only (docs.OTHERS: flagada's flags)."""
    imports = re.findall(r'#import "@preview/([a-z-]+):([0-9.]+)"', MANUALS[package].split("\n= ")[0])
    assert imports[:1] == [(package, VERSION)]
    assert all(docs.OTHERS.get(name) == version for name, version in imports[1:]), imports[1:]
    assert f'#let version = "{VERSION}"' in MANUALS[package]
    docs.manual(package, tmp_path / "manual.pdf")
    assert (tmp_path / "manual.pdf").read_bytes().startswith(b"%PDF")


def test_the_manuals_quote_the_refusals_as_the_map_says_them():
    """Each refusal a manual shows is the map's own message for its code; the past's are in
    notosaurus-atlas-history's manual."""
    assert len(REFUSALS) >= 10
    assert any(past for *_, past in REFUSALS)
    for code, message, past in REFUSALS:
        with pytest.raises(Refused) as refused:
            compile_svg(code, past=past)
        assert message in str(refused.value), code


def test_the_manuals_link_each_other_and_the_site_serves_both():
    """The manuals link to each other's PDF on the site, by the names the site gives them."""
    site = "https://cchabanois.github.io/notosaurus-atlas/"
    assert site + docs.MANUAL_PDFS[PAST] in MANUALS[PRESENT]
    assert site + docs.MANUAL_PDFS[PRESENT] in MANUALS[PAST]


GALLERY = docs.gallery_maps()


def test_the_gallery_has_every_region_and_every_example_one():
    """The gallery by region of the world: each region a map of its own at least; each of
    notosaurus-atlas's examples in one; no map in a folder that is no region (or the past's)."""
    assert all(docs.gallery_maps(region) for region, _ in docs.REGIONS)
    assert docs.gallery_maps(docs.PAST_FOLDER)
    assert {e.stem for e in docs.examples(PRESENT)} == set(docs.EXAMPLE_REGIONS)
    assert set(docs.EXAMPLE_REGIONS.values()) <= {r for r, _ in docs.REGIONS}
    folders = {p.parent.name for p in docs.GALLERY.rglob("*.typ")}
    assert folders <= {r for r, _ in docs.REGIONS} | {docs.PAST_FOLDER}
    assert not list(docs.GALLERY.rglob("*.png"))  # (drawn as the site is built, never committed)


@pytest.mark.parametrize("map_", GALLERY, ids=lambda p: p.stem)
def test_a_gallery_map_is_drawn(map_):
    """Every map of the gallery a document as its reader writes it (notosaurus-atlas at the
    packages' version, notosaurus-atlas-history for the past's; its first line what it shows),
    drawn: a refusal fails."""
    imports = re.findall(r'#import "@preview/([a-z-]+):([0-9.]+)"', map_.read_text(encoding="utf-8"))
    assert imports == [(PAST if map_.parent.name == docs.PAST_FOLDER else PRESENT, VERSION)]
    assert docs.title(map_)
    assert docs.render(map_)


def test_the_live_demo_starts_from_every_map_of_todays_gallery():
    """The live demo (docs/demo.html) offers the gallery by region, today's world then the past
    years, each map's document as the gallery shows it; its page names both archives it mounts
    by the packages' version (__VERSION__, filled as the site is built), never a version of its
    own."""
    groups = docs.demo_maps()
    assert [g["heading"] for g in groups] == [heading for _, heading in docs.REGIONS] + [docs.PAST_HEADING]
    ids = [m["id"] for g in groups for m in g["maps"]]
    own = [e.stem for e in docs.examples() if not docs.others(e)]  # (the atlas alone: the demo mounts no other)
    assert sorted(ids) == sorted(own + [m.stem for m in docs.gallery_maps()])
    assert "flags" not in ids
    assert len(ids) == len(set(ids))  # (an id each: the menu's value, the link's #example=)
    page = docs.DEMO.read_text(encoding="utf-8")
    assert 'data-atlas="notosaurus-atlas-__VERSION__.tar.gz"' in page
    assert 'data-history="notosaurus-atlas-history-__VERSION__.tar.gz"' in page
    assert 'fetch("maps.json")' in (ROOT / "tools" / "demo" / "demo.js").read_text(encoding="utf-8")
    assert not re.search(r"notosaurus-atlas-\d+\.\d+\.\d+", page)


def test_the_live_demo_fetches_nothing_from_a_server_of_anothers():
    """The live demo's page and script load nothing from another's server (a CDN serving them
    other code one day): its script bundled from packages at exact versions (package-lock.json
    their hashes), typst.ts's WebAssembly and its fonts the site's own, each font checked by its
    sha256."""

    demo = ROOT / "tools" / "demo"
    script = (demo / "demo.js").read_text(encoding="utf-8")
    page = docs.DEMO.read_text(encoding="utf-8")
    for text in (page, script):
        loads = re.findall(r'(?:src|href)="(https?://[^"]+)"|from "(https?://[^"]+)"|fetch\("(https?://[^"]+)"', text)
        assert [u for found in loads for u in found if u and "github.com/cchabanois" not in u] == []
        assert "preconnect" not in text and "esm.sh" not in text and "jsdelivr" not in text
    package = json.loads((demo / "package.json").read_text(encoding="utf-8"))
    versions = {**package["dependencies"], **package["devDependencies"]}
    assert all(re.fullmatch(r"\d+\.\d+\.\d+", v) for v in versions.values()), versions
    lock = json.loads((demo / "package-lock.json").read_text(encoding="utf-8"))
    assert all(info.get("integrity") for path, info in lock["packages"].items() if path)
    fonts = json.loads((demo / "fonts.json").read_text(encoding="utf-8"))
    assert fonts["files"] and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in fonts["files"].values())


def test_the_manuals_table_names_every_parameter_of_map():
    """The manual's "All the parameters" table names every parameter of map's, as the README's
    table does; detail and lenient were missing from it. But borders, notosaurus-atlas-history's,
    said under the table."""
    manual = (ROOT / "docs" / "manual.typ").read_text(encoding="utf-8")
    table = manual.split("= All the parameters <summary>", 1)[1].split("\n)\n", 1)[0]
    named = set(re.findall(r"^  \[((?:`[a-z-]+`(?:, )?)+)\]", table, re.M))
    names = {n for cell in named for n in re.findall(r"`([a-z-]+)`", cell)}
    code = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "packages" / PRESENT).glob("*.typ")))
    signature = code.split("#let map(", 1)[1].split(") = {", 1)[0]
    taken = set(re.findall(r"(?<![\w-])([a-z][a-z-]*):", signature))
    assert taken - {"borders"} == names, (taken - {"borders"}) ^ names


def test_the_live_demo_helps_with_every_parameter_of_map():
    """The live demo's editor helps with map's parameters as the README tables them
    (params.json): every row read, each name one of map's own; its code's reading (help.js)
    tested by help.test.mjs, run here."""
    found = docs.demo_parameters()
    readme = (ROOT / "packages" / "notosaurus-atlas" / "README.md").read_text(encoding="utf-8")
    table = readme.split("\n## Parameters\n", 1)[1].split("\n## ", 1)[0]
    assert len([row for row in found["rows"] if "package" not in row]) == table.count("\n| `") > 15
    assert found["intro"].startswith("Every parameter is optional")
    # (its whole paragraph, on one line: never a sentence cut where the README wraps it)
    assert "\n" not in found["intro"] and found["intro"].endswith('`countries: "France"`.')
    # (the package's code: internal.typ and the files it imports)
    code = "".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "packages" / PRESENT).glob("*.typ")))
    signature = code.split("#let map(", 1)[1].split(") = {", 1)[0]
    # (a name whole, its hyphens too: icon-set, never set)
    taken = set(re.findall(r"(?<![\w-])([a-z][a-z-]*):", signature))
    names = [n for row in found["rows"] for n in row["names"]]
    assert names and set(names) <= taken and all(row["takes"] and row["draws"] for row in found["rows"])
    # (every parameter of map's in the table: one the table lacks has no help; but borders, and
    # year, notosaurus-atlas-history's, from its README)
    assert taken - {"borders"} == set(names), (taken - {"borders"}) ^ set(names)
    (year,) = [row for row in found["rows"] if row.get("package")]
    assert year["names"] == ["year"] and year["package"] == PAST and "1815" in year["takes"]
    assert year["draws"].startswith("the states of that year")
    # (labels' keys, as the table gives them, the kinds the map takes)
    labels = next(row for row in found["rows"] if row["names"] == ["labels"])
    kinds = re.search(r"#let label-kinds = \(([^)]*)\)", code)
    assert kinds and re.findall(r"([a-z]+):", labels["takes"]) == re.findall(r'"([a-z]+)"', kinds[1])
    routes = next(row for row in found["rows"] if "routes" in row["names"])
    assert "places:" in routes["takes"]
    node = shutil.which("node")
    if node is None:
        pytest.skip("no Node.js for help.test.mjs")
    # (a where() that never ends fails there in a second; the timeout if Node itself hangs)
    run = subprocess.run(
        [node, "--test", "tools/demo/help.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_the_live_demo_offers_every_key_the_map_takes():
    """Every key a parameter's dictionaries take (read.typ's item-read and known-keys: a zone's
    key, a shades' shape, a point's key, a group's empire) is among those the editor offers and
    helps with (help.js's keysOf, on params.json): a key the README names in a form after the
    first, or notosaurus-atlas-history's (offered on a past map), never forgotten."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("no Node.js for help.js")
    code = (ROOT / "packages" / PRESENT / "read.typ").read_text(encoding="utf-8")
    # (each dictionary's name in read.typ: its parameter's; the British spellings as the README's)
    params = {"g": "groups", "r": "routes", "f": "flows", "z": "zones", "p": "points", "l": "lines"}
    british = {"colour": "color", "centre": "center"}
    taken: dict[str, set[str]] = {}
    for item, keys in re.findall(r"(?:item-read|known-keys)\((\w+), \(([^)]*)\)", code):
        param = params.get(item, item)
        taken.setdefault(param, set()).update(british.get(k, k) for k in re.findall(r'"([a-z]+)"', keys))
    assert {"groups", "zones", "shades", "points", "circles"} <= taken.keys()
    rows = json.dumps(docs.demo_parameters()["rows"], ensure_ascii=False)
    script = (
        'import("./tools/demo/help.js").then(m => { const rows = JSON.parse(process.argv[1]);'
        " console.log(JSON.stringify(Object.fromEntries("
        " rows.flatMap(r => r.names.map(n => [n, m.keysOf(r, false, true)]))))) })"
    )
    run = subprocess.run([node, "-e", script, rows], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    offered = json.loads(run.stdout)
    missing = {param: sorted(keys - set(offered[param])) for param, keys in taken.items() if keys - set(offered[param])}
    assert not missing, missing


# A literal value as the README's table writes one in backticks: a keyword, a string, a number
LITERAL = re.compile(r'(?:true|false|auto|none|"[^"]*"|\d+)')


def listed_values(takes: str) -> list[str]:
    """The values a row's "takes" lists, when it lists few: its literals outside parentheses (in
    them, examples: `("Paris", "La Défense")`, a step in degrees (10)), when one is a keyword (`true`,
    `auto`, …) or all are strings (`"north"` or `"south"`); else none (names, forms, lengths)."""
    depth, codes = 0, []
    for i, part in enumerate(takes.split("`")):
        if i % 2 == 0:
            depth += part.count("(") - part.count(")")
        elif depth == 0:
            codes.append(part)
    found = [c for c in codes if LITERAL.fullmatch(c)]
    keyword = any(c in ("true", "false", "auto", "none") for c in found)
    return found if keyword or (codes and len(found) == len(codes) and all(c.startswith('"') for c in codes)) else []


def test_the_live_demo_completes_every_value_the_readme_lists():
    """Every value a parameter takes that the README's table lists, when it lists few (`true`,
    `false`, `auto`, `"north"`), is among those the editor completes (help.js's VALUES): a
    parameter added to the table with its values is completed, never forgotten."""
    assert listed_values('`"north"` or `"south"`') == ['"north"', '"south"']
    assert listed_values(
        '`auto`, `false`, the names of places the map marks (`"Paris"`, `("Paris", "La Défense")`)'
    ) == ["auto", "false"]
    assert listed_values('ISO codes (`"ESP"`, `"ES"`) or names (`"Spain"`)') == []
    assert listed_values('Wikidata items (`"Q8717"`), `"Name, CC"`; the largest `(largest: 5, each: true)`') == []
    assert listed_values("lengths (`8cm`, `7cm`)") == []
    node = shutil.which("node")
    if node is None:
        pytest.skip("no Node.js for help.js")
    script = 'import("./tools/demo/help.js").then(m => console.log(JSON.stringify(m.VALUES)))'
    run = subprocess.run([node, "-e", script], cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    values = json.loads(run.stdout)
    rows = docs.demo_parameters()["rows"]
    listed = {name: listed_values(row["takes"]) for row in rows for name in row["names"]}
    assert listed["projection"] and listed["lenient"] and listed["pole"]
    missing = {name: [v for v in found if v not in values.get(name, [])] for name, found in listed.items()}
    assert not {name: m for name, m in missing.items() if m}, missing


def test_the_live_demo_shows_no_link_that_runs_script():
    """A shared map's code is anyone's (#code=…) and Typst writes its links as written: the map
    the page shows (innerHTML) has its links not http(s) left out (links.js, links.test.mjs)
    before anyone can click one, #link("javascript:…") never the page's script."""
    demo = (ROOT / "tools" / "demo" / "demo.js").read_text(encoding="utf-8")
    # (the statement after each, its comments passed)
    shown = re.findall(r"\$\(\"map\"\)\.innerHTML = [^;]+;\n(?:\s*//.*\n)*(.*)", demo)
    assert shown and all('dropUnsafeLinks($("map"))' in line for line in shown), shown
    node = shutil.which("node")
    if node is None:
        pytest.skip("no Node.js for links.test.mjs")
    run = subprocess.run(
        [node, "--test", "tools/demo/links.test.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_the_live_demo_completes_places_from_the_atlas():
    """The live demo's editor completes places from the atlas's own archive (places.js), as the
    page reads it: places.test.mjs, on its small atlas and on the archive built (its CBOR read
    by cborg, the demo's package: npm ci --prefix tools/demo first)."""
    import os

    node = shutil.which("node")
    if node is None:
        pytest.skip("no Node.js for places.test.mjs")
    built = archive(PRESENT)
    if built is None and os.environ.get("ATLAS_QUICK"):
        pytest.skip("needs the built atlas (ATLAS_QUICK: the tests that need none only)")
    assert (ROOT / "tools" / "demo" / "node_modules" / "cborg").is_dir(), "npm ci --prefix tools/demo"
    assert built is not None, "no notosaurus-atlas archive: python tools/atlas.py"
    run = subprocess.run(
        [node, "--test", "tools/demo/places.test.mjs"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "ATLAS_ARCHIVE": str(built), "ATLAS_HISTORY_ARCHIVE": str(archive(PAST) or "")},
    )
    assert run.returncode == 0, run.stdout + run.stderr
    assert "# skip 0" in run.stdout or "ℹ skipped 0" in run.stdout, run.stdout


def test_natural_earth_credited_as_its_terms_suggest():
    """Natural Earth, most of the data, credited with its long text (its terms of use's) in each
    package's README, the repository's (its logo too) and each manual (its logo on the title
    page, from the shared style)."""
    credit = "Made with Natural Earth. Free vector and raster map data @"
    for name in (PRESENT, PAST):
        assert credit in (ROOT / "packages" / name / "README.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert credit in readme and "(docs/natural-earth.png)" in readme
    assert (ROOT / "docs" / "natural-earth.png").is_file()
    style = (ROOT / "docs" / "manual-style.typ").read_text(encoding="utf-8")
    assert credit in style and "natural-earth-logo(" in style.split("outline(")[0].split("page(numbering")[1]
    assert all("#natural-earth-credit" in text for text in MANUALS.values())


def _call_end(text: str) -> int | None:
    """Where the Typst call text starts with ends (`#name(…)[…]`, `#{…}`): after its last
    bracket, raw text and strings in it passed whole; None when it starts with no call."""
    head = re.match(r"#(?:[A-Za-z][\w.-]*)?(?=[(\[{])", text)
    if head is None:
        return None
    closing = {"(": ")", "[": "]", "{": "}"}
    i = head.end()
    while i < len(text) and text[i] in closing:
        stack, i = [text[i]], i + 1
        while stack and i < len(text):
            c = text[i]
            if c in '`"':
                quote = "`" * (len(text[i:]) - len(text[i:].lstrip("`"))) if c == "`" else '"'
                end = text.find(quote, i + len(quote))
                i = (end if end >= 0 else len(text)) + len(quote)
                continue
            if c in closing:
                stack.append(c)
            elif c == closing[stack[-1]]:
                stack.pop()
            i += 1
    return i


def prose_paragraphs(text: str) -> list[str]:
    """A manual's prose paragraphs: its blocks between blank lines, but the Typst calls that are a
    block alone (an example, a refusal, a table, a grid: blank lines in them too), the raw blocks
    (code), the rules (`#set`, `#let`…), and the headings, lists and comments (a block stops where
    one starts); a paragraph starting with a call and going on (`#parameter(…) takes…`) is
    prose."""
    kept, at = [], 0
    for start in re.finditer(r"(?:\A|\n[ \t]*\n)\s*(#)", text):
        if start.start(1) < at:
            continue
        end = _call_end(text[start.start(1) :])
        if end is not None and not text[start.start(1) + end :].split("\n", 1)[0].strip():
            kept.append(text[at : start.start(1)])
            at = start.start(1) + end
    text = re.sub(r"```.*?```", "", "".join(kept) + text[at:], flags=re.S)
    found = []
    for block in re.split(r"\n[ \t]*\n", text):
        lines = []
        for line in block.strip().splitlines():
            if re.match(r"\s*(=|- |\+ |//)", line):
                break
            lines.append(line)
        paragraph = "\n".join(lines).strip()
        if paragraph and not re.match(r"#(let|set|show|import|include)\b", paragraph):
            found.append(paragraph)
    return found


def test_prose_paragraphs_are_told_from_the_rest():
    text = (
        '= Heading\n\n#parameter("zoom") takes:\n\n- `auto`: one\n- `false`: none\n\n'
        '#example(```typ\n#map(countries: "France")\n\nmore\n```, beside: false)\n\n'
        '#refusal(`#map(rivers: "X")`, `no river (here)`)\n\n#table(\n  columns: 2,\n\n  [a], [b],\n)\n\n'
        '#set text(lang: "fr")\n\nA sentence, #link("https://x")[a link]; then more.\n// a comment\n\n'
        'It draws the maps of\n#link("https://x")[notosaurus-atlas]\nwith past borders.'
    )
    assert prose_paragraphs(text) == [
        '#parameter("zoom") takes:',
        'A sentence, #link("https://x")[a link]; then more.',
        'It draws the maps of\n#link("https://x")[notosaurus-atlas]\nwith past borders.',
    ]


@pytest.mark.parametrize("package", [PRESENT, PAST])
def test_a_manuals_paragraphs_are_short(package):
    """No prose paragraph of a manual is over 120 words: one idea each, read at a glance (the
    zoom insets' was 579, the projections' 425). A longer one is split by topic, or made a list;
    what tells how the map works and not what one sees or writes goes to docs/how-it-works.md."""
    long = [p for p in prose_paragraphs(MANUALS[package]) if len(p.split()) > 120]
    assert not long, [f"{len(p.split())} words: {' '.join(p.split()[:12])}…" for p in long]
