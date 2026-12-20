"""notosaurus-atlas: its data as the map reads it: capitals, name points, outlines (coarse
for wide frames, borders shared once, valid at 1:10m), a past year left to
notosaurus-atlas-history, a package exporting only what a document uses (atlas_typst: how a map
is drawn here)."""

import json
import re

import pytest
from atlas_typst import ROOT, VERSION, Refused, atlas_folder, compile_svg, internals, land, read_data
from map_helpers import _atlas_folder


@pytest.mark.parametrize(
    ("country", "capitals", "not_capitals"),
    [
        ("TZA", {"dodoma"}, {"dar es salaam"}),  # Natural Earth's: its seat of government
        ("BEN", {"porto novo"}, {"cotonou"}),
        ("BDI", {"gitega"}, {"bujumbura"}),  # since 2019, Natural Earth never told
        ("CIV", {"yamoussoukro"}, {"abidjan"}),  # Abidjan's ended in 1983, Natural Earth marks both
        ("NLD", {"amsterdam"}, {"the hague"}),  # (Natural Earth's "official" one: The Hague)
        ("BOL", {"sucre", "la paz"}, set()),
        ("GRL", {"nuuk"}, set()),  # a territory's too (Natural Earth marks none)
        ("GNQ", set(), {"malabo"}),  # Ciudad de la Paz since 2026: a town Natural Earth lacks
    ],
)
def test_a_countrys_capitals_are_wikidatas(country, capitals, not_capitals):
    """A country's capitals as Wikidata gives them (tools/atlas-capitals.json), not Natural
    Earth's ADM0CAP: its seat of government where they differ, not kept up."""
    folder, _ = _atlas_folder()
    towns = [c for c in read_data(folder / "atlas.cbor")["cities"] if c["c"] == country]
    marked = {k for c in towns if c["cap"] for k in c["k"]}
    assert capitals <= marked
    assert not not_capitals & marked
    assert len([c for c in towns if c["cap"]]) == len(capitals)


def test_every_countrys_capitals_are_kept():
    """tools/atlas-capitals.json holds every country Natural Earth gives a Wikidata item:
    a build (the CI's) asks Wikidata nothing."""
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas_world

    kept = json.loads(atlas_world.CAPITALS_FILE.read_text(encoding="utf-8"))
    assert len(kept) >= 240
    assert all(isinstance(c, list) and all(len(x) in (2, 4) for x in c) for c in kept.values())


@pytest.mark.parametrize("land", ["La Réunion", "Bermudes", "Sainte-Hélène", "îles Caïmans", "Guadeloupe"])
def test_a_small_land_has_its_real_outline(land):
    """An inset magnifies a small land: its outline from Natural Earth's 1:10m regions, by its
    own size (La Réunion was a heptagon, Bermuda and Saint Helena triangles: the countries'
    1:50m outline simplified at their scale)."""
    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    code = next(code for code, c in countries.items() if land.lower() in (n.lower() for n in c["n"]))
    assert max(len(r) for r in countries[code]["r"]) >= 14, countries[code]["r"]


def _atlas_shapes():
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas_shapes

    return atlas_shapes


def test_coarse_outlines_keep_neighbours_joined_and_leave_specks_out():
    """A wide frame's outlines (tools/atlas_shapes.py, coarsen): fewer points; a border two countries
    share simplified once (the same points in both); a speck of an island left out, never a
    country's largest part."""
    shapes = _atlas_shapes()
    scale = shapes.SCALE
    # two countries side by side, their border a zigzag of 1/100° steps; one with a speck
    zig = [[0, y * 10 + (y % 2) * 3] for y in range(101)]
    west = [[-2000, 0], *zig, [-2000, 1000]]
    east = [*zig, [2000, 1000], [2000, 0]]
    speck = [[3000, 3000], [3010, 3000], [3010, 3010]]
    tiny = [[5000, 5000], [5004, 5000], [5004, 5004]]
    countries = {"W": {"r": [west]}, "E": {"r": [east, speck]}, "T": {"r": [tiny]}}
    coarse = shapes.coarsen(countries)
    assert sum(map(len, coarse["W"])) < len(west)
    assert len(coarse["E"]) == 1, "the speck left out"
    shared_w = {tuple(p) for p in coarse["W"][0] if 0 < p[1] < 1000 and abs(p[0]) < 10}
    shared_e = {tuple(p) for p in coarse["E"][0] if 0 < p[1] < 1000 and abs(p[0]) < 10}
    assert shared_w == shared_e, "the border the same in both"
    assert "T" not in coarse or coarse["T"], "a country's only part never dropped"
    assert scale == 100


def test_wide_maps_read_coarse_outlines():
    """The atlas ships each country's coarse outline in a file of its own (read only by a
    wide map), fewer points than the fine ones (the past's: test_history)."""
    folder, _ = _atlas_folder()
    fine = read_data(folder / "atlas.cbor")["countries"]
    coarse = read_data(folder / "coarse.cbor")
    assert len(coarse) > 150
    count = lambda rings: sum(len(r) for r in rings)  # noqa: E731
    assert sum(count(r) for r in coarse.values()) * 3 < sum(count(fine[c]["r"]) for c in coarse)


@pytest.mark.parametrize("year", [1815, 1914, 1991])
def test_a_past_year_is_the_history_packages(year):
    """The past's borders are another package's (notosaurus-atlas-history, its data apart): this
    one's map refuses a past year, saying which package's map draws it; never today's borders
    drawn for then. A year of today's borders (from 1992) is today's map."""
    with pytest.raises(Refused, match=rf"a map of {year} needs the borders of then.*notosaurus-atlas-history"):
        compile_svg(f'#map(year: {year}, countries: ("France",))')
    assert compile_svg('#map(year: 2005, countries: ("France",))') == compile_svg('#map(countries: ("France",))')


def test_the_present_package_holds_no_past():
    """Nothing of the past's data in notosaurus-atlas: no borders, no years, no past states'
    names (a name refused on today's map said a state of the past only by the history's map)."""
    folder = atlas_folder()
    assert not (folder / "borders").exists() and not (folder / "history.cbor").exists()
    assert "years" not in read_data(folder / "atlas.cbor")
    assert set(read_data(folder / "names.cbor")) == {"regions"}
    with pytest.raises(Refused) as refused:
        compile_svg('#map(countries: ("Prusse",))')
    assert "state of the past" not in str(refused.value)


def test_a_package_exports_only_what_a_document_uses():
    """`#import "@preview/notosaurus-atlas:…": *` binds map, population and the icons' only:
    it bound every helper (size, far, atlas, palette…), a document's own names shadowed."""
    for package in ("notosaurus-atlas", "notosaurus-atlas-history"):
        names = internals(
            f'#import "@preview/{package}:{VERSION}" as m\n#metadata(dictionary(m).keys().sorted()) <found>'
        )
        assert names == ["atlas-icon", "map", "map-icons", "population"], package


def test_a_border_two_countries_share_drawn_once_on_the_same_points():
    """Two neighbours' common border was thinned by each on its own (a point within a point of
    the last one kept skipped, from wherever its ring starts): each kept other points, the
    border drawn twice a little apart, as if gone over again. Thinned now by the page's cells
    (the geometry plugin's thinned), the same point kept in a cell whoever draws it, whichever
    way: of their common points, those one keeps the other keeps too, at a scale where most are
    left out (a page 0.02pt an atlas unit)."""
    kept = internals(
        """
#let page(code) = country-rings(atlas().countries.at(code)).map(ring => points-of(ring).map(((x, y)) =>
  (x * 0.02pt, -y * 0.02pt)))
#let common = page("IRN").join().filter(q => page("IRQ").join().contains(q))
#let config = cbor.encode((plane: false, projection: "equirectangular", sign: 1, s: atlas-scale,
  consts: (rad: 0, deg: 0, big: 0, n: 0, c: 0, r0: 0, middle: 0, lon0: 0, sin1: 0, cos1: 0, a1: 0, a2: 0, a3: 0,
  a4: 0, mm: 0), k: 1, x0: 0, y0: 0,
  unit: 0.02pt / RAW, step: 1, fx0: -1e9, fx1: 1e9, fy0: -1e9, fy1: 1e9))
#let thinned(rings) = eval(str(geometry.lines(config, cbor.encode(((k: "cut", l: rings),)))), scope: (r: RAW)).first()
#let kept(code) = thinned(country-rings(atlas().countries.at(code))).join().filter(q => common.contains(q))
#metadata((common.len(), kept("IRN").filter(q => q not in kept("IRQ")).len(), kept("IRN").len())) <found>
"""
    )
    common, apart, iran = kept
    assert common > 20 and iran < common, kept  # (a scale where points are left out)
    assert apart <= 1, kept  # (one at most: the cell at their border's end, a third country's there)


def _vertices(svg: str, stroke: str) -> list[tuple[float, float]]:
    """The vertices of every path outlined in `stroke`, in points (Typst's relative m, l, h, v)."""
    found = []
    for d in re.findall(rf'<path[^>]*stroke="{stroke}"[^>]*\sd="([^"]+)"', svg):
        x = y = 0.0
        command = ""
        tokens = re.findall(r"[MmLlHhVvZz]|-?[\d.]+(?:e-?\d+)?", d)
        i = 0
        while i < len(tokens):
            if tokens[i].isalpha():
                command, i = tokens[i], i + 1
                continue
            if command in "MmLl":
                dx, dy = float(tokens[i]), float(tokens[i + 1])
                x, y = (x + dx, y + dy) if command.islower() else (dx, dy)
                i += 2
            elif command in "Hh":
                x, i = (x if command == "h" else 0) + float(tokens[i]), i + 1
            else:
                y, i = (y if command == "v" else 0) + float(tokens[i]), i + 1
            found.append((round(x, 2), round(y, 2)))
    return found


def test_a_country_whose_regions_are_drawn_outlined_as_they_make_it():
    """France's regions drawn, its black outline was its own (Natural Earth's 1:50m country,
    simplified alone): a coarser line beside the regions' (1:10m, simplified together), the
    regions over it here and there. Its outline now the one its regions make (their union's
    outer rings, regions/<code>.cbor's "outline"): its points theirs."""
    svg = compile_svg('#map(countries: "France", regions: ("Bretagne", "Normandie"), labels: false)')
    outline = _vertices(svg, "#000000")
    regions = set(_vertices(svg, "#969696"))
    shared = sum(1 for v in outline if v in regions)
    assert len(outline) > 100 and shared / len(outline) > 0.9, (len(outline), shared)


def test_the_countries_are_drawn_at_1_10m_on_valid_outlines():
    """The countries on Natural Earth's 1:10m shapes (1:50m's list): their outlines, on the
    atlas's grid, never cross themselves (each point rounded alone made 30 of them do,
    Norway's and Canada's among them); a unit 1:10m alone cuts out is its country's
    (Baikonur, Kazakhstan's); a passage the grid closes is joined for the sea routes (the
    Bosporus: the Black Sea's ports reached)."""
    import shapely

    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    crossing = [
        code
        for code, c in countries.items()
        if any(len(r) >= 3 and not shapely.Polygon([(x / 100, y / 100) for x, y in r]).is_valid for r in c["r"])
    ]
    assert crossing == []
    norway = sum(len(r) for r in countries["NOR"]["r"])
    assert norway > 2000  # (1:50m's: some 900)
    kazakhstan = land(countries["KAZ"]["r"])
    assert kazakhstan.contains(shapely.Point(63.3, 45.9))  # (Baikonur)
    assert read_data(folder / "ways.cbor")["joined"]


def test_a_countrys_name_point_is_in_atlas_cbor():
    """A map naming its countries read ways.cbor (its largest file, 1.5 MB) for their name
    points alone: France and Spain named took 2.8 s, 1 s without. Each country's point is in
    atlas.cbor too, ways.cbor's own; a map with no route nor flow never reads ways.cbor."""
    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    ways = read_data(folder / "ways.cbor")["countries"]
    assert all("at" in c for c in countries.values())
    assert {code: c["at"] for code, c in countries.items() if code in ways} == {
        code: w["at"] for code, w in ways.items() if code in countries
    }
    # (the package's code: internal.typ and the files it imports)
    package = ROOT / "packages" / "notosaurus-atlas"
    code = "".join(p.read_text(encoding="utf-8") for p in sorted(package.glob("*.typ")))
    assert code.count('cbor("ways.cbor")') == 1  # (read-routes' and read-flows' only)
