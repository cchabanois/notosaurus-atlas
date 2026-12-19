"""notosaurus-atlas: the land's elevation (`elevation: true`): its levels' data
(tools/atlas_elevation.py: classes nested, within the land, the ice apart, their sizes; the fine
level's tiles too, their seams), the tints a map draws on every projection, in black and white,
beside what else colours the land, and its legend in each language (atlas_typst: how a map is
drawn here)."""

import functools
import gzip
import re
import sys

import cbor2
import pytest
import shapely
from atlas_typst import ROOT, Refused, _points, compile_svg, internals, land, read_data
from atlas_typst import polygons as ring_polygons
from map_helpers import _atlas_folder, _fills, _point, _under_dots

sys.path.insert(0, str(ROOT / "tools"))
from atlas_elevation import FINE, LEVELS, LOWLANDS, THRESHOLDS, by_class

# (draw.typ's: each class's tint, the lowest the land's own fill, and in black and white)
TINTS = ("#a8d38f", "#e4e7a2", "#f3d08c", "#dfa263", "#b97a4b", "#8c5639")
GREYS = ("#f4f4f4", "#e0e0e0", "#cacaca", "#b0b0b0", "#949494", "#767676")
# (the size a level's file may grow to, in bytes: a map reads it whole, or its cells near the frame)
MOST = {"coarse": 120_000, "medium": 450_000, "normal": 950_000}


def _level(level: str) -> dict:
    folder, _ = _atlas_folder()
    return cbor2.loads((folder / "elevation" / f"{level}.cbor").read_bytes())


def _shape(polygons: list):
    """A class's or the ice's polygons (each its outer ring and its holes) as one shape, in degrees."""
    found = []
    for p in polygons:
        rings = [[(x / 100, y / 100) for x, y in _points(r)] for r in p["r"]]
        found.append(shapely.make_valid(shapely.Polygon(rings[0], rings[1:])))
    return shapely.union_all(found)


@pytest.fixture(scope="module", params=list(LEVELS))
def level(request):
    return request.param, _level(request.param)


def test_a_levels_classes_are_the_thresholds_each_with_its_polygons(level):
    """Each level holds the classes from the second up (the lowest is the land itself), their
    lower bounds THRESHOLDS, each class some polygons, each its box and its rings."""
    _, data = level
    assert data["t"] == list(THRESHOLDS)
    assert len(data["l"]) == len(THRESHOLDS)
    assert all(len(polygons) > 0 for polygons in data["l"]) and len(data["i"]) > 0
    for p in [p for polygons in data["l"] for p in polygons] + data["i"]:
        points = [q for r in p["r"] for q in _points(r)]
        x0, y0, x1, y1 = p["b"]
        assert all(len(r) >= 6 for r in p["r"])
        assert all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in points)


def test_a_levels_classes_are_nested_within_the_land_the_ice_apart(level):
    """Each class lies within the one below (drawn over it, never past it), the second within
    the land its maps draw (a coarse map's coarse outlines, the countries' own else: the tints
    never past the coast), and the ice in none of them (drawn white over them)."""
    name, data = level
    folder, _ = _atlas_folder()
    atlas = read_data(folder / "atlas.cbor")["countries"]
    if name == "coarse":
        coarse = read_data(folder / "coarse.cbor")
        rings = [r for code, c in atlas.items() for r in coarse.get(code, c.get("r", []))]
    else:
        rings = [r for c in atlas.values() for r in c.get("r", [])]
    below = land(rings)
    ice = _shape(data["i"])
    # (a hundredth of a degree's rounding, the grid's, along their edges)
    slack = lambda shape: shape.length * 0.01 + 1e-6  # noqa: E731
    assert shapely.difference(ice, below).area <= slack(ice)
    for polygons in data["l"]:
        shape = _shape(polygons)
        assert shapely.difference(shape, below).area <= slack(shape)
        assert shapely.intersection(shape, ice).area <= slack(shape)
        below = shape


def test_a_levels_file_stays_light(level):
    """A level's file within its budget (MOST): a world map reads the coarse one whole, a
    continent's and a country's their cells near the frame."""
    name, _ = level
    folder, _ = _atlas_folder()
    assert (folder / "elevation" / f"{name}.cbor").stat().st_size <= MOST[name]


@pytest.mark.parametrize(
    ("point", "found"),
    [
        ((2.35, 48.85), {0}),  # Paris, the lowlands
        ((2.8, 45.5), {2, 3}),  # the Massif central, over 1,000 m (500 m, smoothed on a world map)
        ((90, 33), {5}),  # Tibet, over 3,000 m
        ((-68, -18), {5}),  # the Altiplano
        ((-40, 75), "ice"),  # Greenland's ice sheet
        ((0, -80), "ice"),  # Antarctica's
    ],
)
def test_the_tints_are_the_terrains(point, found):
    """A place's class (the last whose area holds it: 0 the lowest, the land itself), or the
    ice, on every level."""
    for name in LEVELS:
        data = _level(name)
        at = shapely.Point(point)
        if found == "ice":
            assert _shape(data["i"]).contains(at), name
            continue
        held = [i + 1 for i, polygons in enumerate(data["l"]) if _shape(polygons).contains(at)]
        assert (held[-1] if held else 0) in found, name


@pytest.mark.parametrize(
    "body",
    [
        'countries: "France"',  # equirectangular
        'frame: "Europe"',  # Albers
        'frame: "Africa", countries: "Kenya"',  # Lambert's azimuthal
        'cities: ("Paris", "Lima")',  # Equal Earth, the world
        'pole: "north", countries: "Greenland"',  # centred on a pole
        'countries: "Russia", projection: "equal-earth"',  # Chukotka beyond the 180th meridian
        'countries: "Fiji"',  # across the 180th meridian
    ],
)
def test_every_projection_draws_the_tints(body):
    """On each projection, the land in its classes' tints: the lowest the land's own fill, the
    others over it; none without the elevation."""
    raised = set(_fills(compile_svg(f"#map({body}, elevation: true)")))
    assert TINTS[0] in raised and len(raised & set(TINTS[1:])) >= 2
    assert not set(_fills(compile_svg(f"#map({body})"))) & set(TINTS)


def test_in_black_and_white_the_tints_are_greys():
    """print: "bw": the classes in greys, light to dark (a pattern would hide the map's lines);
    no colour of theirs."""
    fills = set(_fills(compile_svg('#map(countries: "Switzerland", elevation: true, print: "bw")')))
    assert set(GREYS) <= fills
    assert not fills & set(TINTS)


def test_far_and_zoom_insets_and_a_past_year_draw_the_tints():
    """A far land's inset (French Guiana beside France), a zoom inset (Paris's), a map of a
    past year (the present's land under the borders of then): each in the tints."""
    insets = compile_svg('#map(countries: "France", cities: ("Paris", "Cayenne"), elevation: true)')
    assert TINTS[0] in _fills(insets)
    zoom = compile_svg('#map(countries: "France", cities: ("Paris", "Versailles", "Saint-Denis"), elevation: true)')
    assert TINTS[0] in _fills(zoom)
    past = compile_svg('#map(year: 1914, countries: "German Empire", elevation: true)', past=True)
    assert set(TINTS[:3]) <= set(_fills(past))


def test_what_colours_the_land_beside_the_elevation():
    """The elevation colours the land: groups and shades, whose colour is their meaning,
    refused, said; a region asked outlined instead of coloured, a zone its dashed line alone, a
    relief its name alone (no tint of theirs over the altitude's)."""
    groups = '#map(groups: ((name: "A", countries: ("France", "Spain")),), elevation: true)'
    with pytest.raises(Refused, match="elevation colours the land by its altitude, groups"):
        compile_svg(groups)
    shades = '#map(shades: (values: ("France": 1, "Spain": 2), unit: "u"), elevation: true)'
    with pytest.raises(Refused, match="elevation colours the land by its altitude, shades"):
        compile_svg(shades)
    with pytest.raises(Refused, match="elevation is true"):
        compile_svg('#map(countries: "France", elevation: "yes")')
    region = compile_svg('#map(countries: "France", regions: "Brittany", elevation: true)')
    plain = compile_svg('#map(countries: "France", regions: "Brittany")')
    assert "#fbd38d" not in _fills(region) and "#fbd38d" in _fills(plain)
    relief = '#map(countries: "France", reliefs: ("Massif central",){})'
    assert len(_fills(compile_svg(relief.format(", elevation: true")))) > 0
    zone = compile_svg('#map(zones: ((legend: "Z", countries: ("France",)),), elevation: true)')
    assert TINTS[0] in _fills(zone)


def _rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


@pytest.mark.parametrize(
    ("body", "lowest"),
    [
        ('zones: ((legend: "Z", countries: ("France",)),), cities: ("Paris", "Bordeaux")', TINTS[0]),
        ('countries: "France", zones: ((legend: "Z", countries: ("Spain",)),), cities: ("Paris", "Seville")', TINTS[0]),
        ('zones: ((legend: "Z", countries: ("Spain", "Portugal")),), cities: ("Seville",), print: "bw"', GREYS[0]),
    ],
)
def test_a_zones_countries_keep_their_lowlands_tint(body, lowest):
    """A zone's countries, neither shown nor around, in their lowest class's tint under 200 m
    (the zone its dashed line alone): never the sea's colour. Under Paris, Bordeaux and Seville,
    the lowlands'."""
    svg = compile_svg(f"#map({body}, labels: false, elevation: true)")
    assert [c for _, c in _under_dots(svg)] == [_rgb(lowest)] * len(_under_dots(svg))


def _keys(svg: str, fill: str) -> int:
    """How many legend keys of a fill (a class's or the ice's sample, outlined grey) a map holds."""
    return len(re.findall(rf'<path fill="{fill}"[^>]*stroke="#6e6e6e"', svg))


@pytest.mark.parametrize(
    ("body", "ice"),
    [
        ('countries: "United States"', 1),  # Alaska and Hawaii
        ('countries: ("France", "Réunion")', 1),  # (the Alps' glaciers on the main map)
        ('countries: "Denmark", cities: ("Copenhagen", "Nuuk")', 1),  # Greenland's ice, its inset's alone
        ('countries: "Denmark"', 0),
    ],
)
def test_the_far_lands_insets_share_the_main_maps_legend(body, ice):
    """A far land's inset draws no legend of its own: the elevation's classes said once, under
    the main map, its ice too when only an inset shows some (Greenland beside Denmark)."""
    svg = compile_svg(f"#map({body}, elevation: true)")
    assert [_keys(svg, t) for t in TINTS] == [1] * len(TINTS)
    assert _keys(svg, "#ffffff") == ice


def test_a_flows_grouped_end_outlined_over_the_tints():
    """A flow's end of several countries (the Maghreb) outlined in its flow's colour beside the
    elevation, never filled over the tints: under Fez and Kairouan, their tints as they are."""
    flows = '(from: (places: ("Morocco", "Algeria", "Tunisia"), name: "Maghreb"), to: "France", value: 3)'
    svg = compile_svg(f'#map(flows: ({flows},), cities: ("Fez", "Kairouan"), labels: false, elevation: true)')
    tints = {_rgb(t) for t in TINTS}
    assert [c in tints for _, c in _under_dots(svg)] == [True, True]


@pytest.mark.parametrize(
    ("shown", "inside", "around"),
    [
        ("Switzerland", "Bern", "Besançon"),  # (France's box, its far lands', holds Switzerland)
        ("Luxembourg", "Luxembourg", "Metz"),  # (France's and Germany's boxes hold it)
        ("Spain", "Madrid", "Toulouse"),
        (("Italy", "San Marino"), "Florence", "Ljubljana"),
        ("Lesotho", "Mokhotlong", "Bloemfontein"),  # (an enclave: in South Africa's ring)
    ],
)
def test_the_countries_around_veiled_the_shown_ones_clear(shown, inside, around):
    """With the elevation, the countries around veiled, the shown ones in their tints: an
    enclave (Lesotho) left out of its holder's veil, a country merely within another's box
    (France's, its far lands' too, holds Switzerland, Spain and Italy) never. The land under a
    town of each: a tint as it is, a paler one."""
    tints = {tuple(int(t[i : i + 2], 16) for i in (1, 3, 5)) for t in TINTS}
    shown = '"' + shown + '"' if isinstance(shown, str) else "(" + ", ".join(f'"{c}"' for c in shown) + ")"
    svg = compile_svg(f'#map(countries: {shown}, cities: ("{inside}", "{around}"), labels: false, elevation: true)')
    (_, north), (_, south) = _under_dots(svg)  # (the northern dot first)
    held, veiled = (north, south) if _point(inside)[1] > _point(around)[1] else (south, north)
    assert held in tints
    assert veiled not in tints


def test_a_far_lands_inset_clear():
    """French Guiana's inset beside France has France around, its rings French Guiana's too:
    the same land, never veiled. Under Paris and Cayenne, each its tint as it is."""
    tints = {tuple(int(t[i : i + 2], 16) for i in (1, 3, 5)) for t in TINTS}
    svg = compile_svg('#map(countries: "France", cities: ("Paris", "Cayenne"), labels: false, elevation: true)')
    assert [c in tints for _, c in _under_dots(svg)] == [True, True]


@pytest.mark.parametrize(
    ("lang", "classes", "title"),
    [
        ("fr", ["< 200 m", "200–500 m", "1 000–2 000 m", "> 3 000 m"], "Altitude"),
        ("en", ["< 200 m", "1,000–2,000 m", "> 3,000 m"], "Elevation"),
        ("de", ["1.000–2.000 m"], "Höhe"),
        ("es", ["1000–2000 m"], "Altitud"),
        ("it", ["1.000–2.000 m"], "Altitudine"),
        ("pt", ["1.000–2.000 m"], "Altitude"),
    ],
)
def test_the_legend_in_each_language(lang, classes, title):
    """The legend's title and classes in the page's languages, the thousands apart as each
    writes them (CLDR's: French a narrow space, English a comma, Spanish none under 10,000)."""
    found = internals(
        f'#let words = ELEVATION-WORDS.at("{lang}")\n'
        f"#metadata((words.title, elevation-classes({list(THRESHOLDS)!r}.map(int), words))) <found>\n".replace(
            "[", "("
        ).replace("]", ")")
    )
    assert found[0] == title
    assert set(classes) <= set(found[1])
    assert len(found[1]) == len(THRESHOLDS) + 1


@pytest.mark.parametrize(
    ("coarse", "fine", "degree", "found"),
    [
        (True, False, 20, "coarse"),
        (False, False, 4.5, "medium"),
        (False, False, 7, "medium"),
        (False, False, 26, "normal"),
        (False, True, 90, "fine"),
    ],
)
def test_a_maps_level_by_its_scale(coarse, fine, degree, found):
    """A wide frame draws the coarse level (its coast the coarse outlines'), a regional map the
    fine one (m.fine: its coast the fine outlines'), a continent the medium one (a degree some
    7 pt long or less on the page), a country the normal one."""
    m = f"(coarse: {str(coarse).lower()}, fine: {str(fine).lower()}, unit: {degree / 100}pt, s: 100)"
    assert internals(f"#metadata(elevation-level({m})) <found>") == found


# The fine level (a regional map's): elevation/fine.cbor its tiles' list, each tile a file of its own


@functools.cache
def _fine_index() -> dict:
    folder, _ = _atlas_folder()
    return cbor2.loads((folder / "elevation" / "fine.cbor").read_bytes())


@functools.cache
def _fine_tile(name: str) -> dict:
    folder, _ = _atlas_folder()
    return cbor2.loads((folder / "elevation" / "fine" / f"{name}.cbor").read_bytes())


def _fine_at(x: float, y: float) -> dict:
    """The fine tile holding a point (in degrees)."""
    (tile,) = [t for t in _fine_index()["c"] if t["b"][0] <= x * 100 < t["b"][2] and t["b"][1] <= y * 100 < t["b"][3]]
    return _fine_tile(tile["f"])


@functools.cache
def _fine_land():
    """The land a regional map draws: each country's fine outline (fine/<code>.cbor), its own else."""
    folder, _ = _atlas_folder()
    atlas = read_data(folder / "atlas.cbor")
    rings = []
    for code, c in atlas["countries"].items():
        own = read_data(folder / "fine" / f"{code}.cbor").get("r") if code in atlas["fine"] else None
        rings += own or c.get("r", [])
    tree_shapes = ring_polygons(rings)
    return tree_shapes, shapely.STRtree(tree_shapes)


def test_the_fine_level_is_tiles_each_its_files():
    """elevation/fine.cbor: the classes' bounds and the tiles, each its box (a cell of FINE's
    degrees on their multiples) and its file's name, the file there; every tile holds something,
    each polygon within its tile and its box."""
    size = FINE[4] * 100
    index = _fine_index()
    folder, _ = _atlas_folder()
    assert index["t"] == list(THRESHOLDS)
    names = [t["f"] for t in index["c"]]
    assert len(names) == len(set(names)) > 1000
    assert sorted(p.stem for p in (folder / "elevation" / "fine").glob("*.cbor")) == sorted(names)
    for t in index["c"]:
        x0, y0, x1, y1 = t["b"]
        assert (x0 % size, y0 % size, x1 - x0, y1 - y0) == (0, 0, size, size)
        tile = _fine_tile(t["f"])
        assert len(tile["l"]) == len(THRESHOLDS) and (any(tile["l"]) or tile["i"])
        for p in [p for layer in tile["l"] for p in layer] + tile["i"]:
            a0, b0, a1, b1 = p["b"]
            assert x0 <= a0 and a1 <= x1 and y0 <= b0 and b1 <= y1, t["f"]
            assert all(a0 <= x <= a1 and b0 <= y <= b1 for r in p["r"] for x, y in _points(r))


@pytest.mark.parametrize("area", [(-10, 40, 15, 50), (5, -35, 35, -20), (75, 25, 95, 35), (-80, -25, -60, -10)])
def test_the_fine_tiles_classes_are_nested_within_the_fine_land_the_ice_apart(area):
    """Each tile's classes lie each within the one below, the second within the land a regional
    map draws (each country's fine outline: the tints never past the coast drawn), the ice in none
    of them: western Europe, southern Africa, the Himalaya, the Andes."""
    shapes, tree = _fine_land()
    slack = lambda shape: shape.length * 0.01 + 1e-6  # noqa: E731
    x0, y0, x1, y1 = (v * 100 for v in area)
    for t in [t for t in _fine_index()["c"] if x0 <= t["b"][0] < x1 and y0 <= t["b"][1] < y1]:
        tile = _fine_tile(t["f"])
        box = shapely.box(*(v / 100 for v in t["b"]))
        below = shapely.intersection(shapely.union_all([shapes[i] for i in tree.query(box)]), box).buffer(0)
        ice = _shape(tile["i"]) if tile["i"] else shapely.Polygon()
        assert shapely.difference(ice, below).area <= slack(ice), t["f"]
        for layer in tile["l"]:
            if not layer:
                below = shapely.Polygon()
                continue
            shape = _shape(layer)
            assert shapely.difference(shape, below).area <= slack(shape), t["f"]
            assert shapely.intersection(shape, ice).area <= slack(shape), t["f"]
            below = shape


def test_the_fine_tiles_cover_the_land_the_normal_level_tints():
    """Wherever the normal level (a country's map) draws a class over the lowlands, in a tile's
    cell, the fine level has that tile, and much the same area of it there: none left out, no
    class lost or doubled by the finer grid."""
    normal = _level("normal")
    hills = _shape(normal["l"][0])
    size = FINE[4]
    found = {tuple(t["b"][:2]): t["f"] for t in _fine_index()["c"]}
    checked = 0
    for i in range(-180 // size, 180 // size):
        for j in range(-60 // size, 80 // size):
            box = shapely.box(i * size, j * size, (i + 1) * size, (j + 1) * size)
            area = shapely.intersection(hills, box).area
            if area < 1:
                continue
            name = found.get((i * size * 100, j * size * 100))
            assert name is not None, (i * size, j * size)
            fine = shapely.intersection(_shape(_fine_tile(name)["l"][0]), box).area
            assert fine == pytest.approx(area, rel=0.2), (name, fine, area)
            checked += 1
    assert checked > 400


def test_the_fine_tiles_meet_without_a_step():
    """Two tiles side by side draw each class to their shared edge at the same places: along
    the edges, what one covers and the other doesn't is under 1 % of what they cover (a class's
    edge put on the grid along a tile's edge, a hundredth of a degree from it: its own, from one
    side; a line crossing it simplified apart in either drew a step, tools/atlas_elevation.py's
    anchored)."""
    tiles = {tuple(t["b"][:2]): t["f"] for t in _fine_index()["c"]}
    size = FINE[4] * 100
    apart = covered = 0.0
    for (x, y), name in tiles.items():
        for other, edge in (
            ((x + size, y), [(x + size, y), (x + size, y + size)]),
            ((x, y + size), [(x, y + size), (x + size, y + size)]),
        ):
            if other not in tiles:
                continue
            line = shapely.LineString([(a / 100, b / 100) for a, b in edge])
            a, b = _fine_tile(name), _fine_tile(tiles[other])
            for one, two in [*zip(a["l"], b["l"], strict=True), (a["i"], b["i"])]:
                seen = [shapely.intersection(_shape(p), line) if p else shapely.LineString() for p in (one, two)]
                apart += shapely.symmetric_difference(*seen).length
                covered += shapely.union(*seen).length
    assert covered > 5000 and apart <= 0.01 * covered, (apart, covered)


def test_a_line_crossing_two_tiles_is_simplified_the_same_in_either():
    """anchored: a ring's piece between two crossings of the tiles' edges simplified apart, those
    crossings kept, so that two windows reading the same line into a tile (each its own part of
    the ring beyond) draw it the same there."""
    import numpy as np
    from atlas_elevation import anchored

    xs = np.linspace(3, 7, 400)
    y = 1 + 0.05 * np.sin(xs * 9)
    # (two rings the same east of 4.5°, each its own west of it, starting elsewhere)
    one = np.vstack([np.column_stack([xs, y]), [[7, 0.5], [4.8, 0.5], [3, 0.5]]])
    wave = np.column_stack([xs, np.where(xs < 4.5, y + 0.2 * np.sin(xs * 4), y)])
    other = np.roll(np.vstack([wave, [[7, 0.5], [4.8, 0.5], [4, 0.2], [3.2, 0.4]]]), 37, axis=0)
    east = lambda ring: sorted(tuple(p) for p in anchored(ring, 0.01, 5) if p[0] >= 5)  # noqa: E731
    found = east(one)
    assert len(found) > 10 and found == east(other)
    assert any(x == 5 for x, _ in found)


def test_the_fine_level_stays_light():
    """The fine level within its budget: its tiles some 1.8 MB gzipped, 3.5 MB unpacked (the
    package under Typst Universe's 15 MiB, which counts its files unpacked: the lowlands' lines
    looser, LOWLANDS), a tile some 60 KB at most (the Karakoram's, its glaciers; a regional map
    reads a few)."""
    folder, _ = _atlas_folder()
    files = sorted((folder / "elevation" / "fine").glob("*.cbor"))
    raw = b"".join(f.read_bytes() for f in files)
    assert len(raw) <= 3_600_000
    assert len(gzip.compress(raw, 9)) <= 1_900_000
    assert max(f.stat().st_size for f in files) <= 70_000
    assert (folder / "elevation" / "fine.cbor").stat().st_size <= 40_000


@pytest.mark.parametrize(
    ("place", "point", "found"),
    [
        ("Rennes", (-1.68, 48.11), {0}),
        ("the Monts d'Arrée", (-3.88, 48.42), {1}),  # their moors over 200 m, Brittany's highest
        ("Interlaken", (7.86, 46.69), {2}),  # a valley floor among the Alps (566 m)
        ("Martigny, the Rhône's valley", (7.07, 46.10), {1, 2}),  # some 470 m, the peaks around over 3,000
        ("Bellinzona, the Ticino's valley", (9.02, 46.19), {1}),  # some 240 m
        ("Saint-Moritz", (9.84, 46.50), {3}),  # the Engadin, some 1,800 m
        ("the Dents du Midi", (6.92, 46.16), {4, 5}),  # 3,257 m
        ("the Matterhorn's glaciers", (7.66, 45.98), {"ice"}),
        ("Thabana Ntlenyana, Lesotho's highest", (29.27, -29.47), {5}),
        ("Maseru", (27.48, -29.31), {3}),  # some 1,600 m
        ("Grenoble", (5.72, 45.19), {1}),  # some 210 m, in the Isère's valley
        ("Crolles, the Grésivaudan", (5.88, 45.28), {1}),  # its floor, between the Chartreuse and Belledonne
        # (a small island's heights, a speck there judged by its area as traced: their corners cut
        # and simplified left them under it)
        ("Tahiti's heights, Mont Orohena", (-149.49, -17.62), {3}),  # 2,241 m; 1,350 on the model
        ("Mount Pelée, Martinique", (-61.17, 14.81), {2}),  # 1,397 m; 978 on the model
        ("Mont Panié, New Caledonia", (164.77, -20.58), {3}),  # 1,629 m
    ],
)
def test_the_fine_tints_are_the_terrains(place, point, found):
    """A place's class on the fine level (the last whose area holds it, 0 the land itself), or
    the ice: a regional map's valleys and heights, as a school atlas's."""
    tile = _fine_at(*point)
    at = shapely.Point(point)
    if _shape(tile["i"]).contains(at):
        assert "ice" in found, place
        return
    held = [i + 1 for i, layer in enumerate(tile["l"]) if _shape(layer).contains(at)]
    assert (held[-1] if held else 0) in found, place


def test_a_regional_map_reads_its_tiles_near_the_frame_only():
    """The fine level's tiles a map reads: those its frame meets (a map of Brittany, the one
    west of Paris's meridian, its western end in none: no height there; one of Lesotho, the two
    it lies across), never the world's."""

    def tiles(west: int, east: int, south: int, north: int) -> list:
        near = f"b => b.at(2) >= {west} and b.at(0) <= {east} and b.at(3) >= {south} and b.at(1) <= {north}"
        file = "elevation-file((coarse: false, fine: true))"
        return sorted(internals(f"#metadata(elevation-tiles((near-frame: {near}), {file})) <found>"))

    assert tiles(-520, -100, 4700, 4900) == ["w5n45"]
    assert tiles(2650, 2990, -3090, -2830) == ["e25s30", "e25s35"]


def test_a_regional_map_draws_the_fine_tints():
    """A map of Corsica (a regional map) draws the fine level's tints: their edges on many more
    points than the normal level holds on the island (a country's map's, angular on a region:
    some 80), its heights over 1,000 m seen."""
    svg = compile_svg(
        '#map(countries: "France", frame: "Corse", labels: false, width: 6cm, height: 8cm, elevation: true)'
    )
    drawn = sum(
        len(re.findall(r"[lL] ", d))
        for d in re.findall(r'<path fill="(?:#e4e7a2|#f3d08c|#dfa263)"[^>]*\sd="([^"]+)"', svg)
    )
    corsica = shapely.box(8.5, 41.3, 9.6, 43.1)
    held = sum(
        1
        for layer in _level("normal")["l"][:3]
        for p in layer
        for r in p["r"]
        for x, y in _points(r)
        if corsica.contains(shapely.Point(x / 100, y / 100))
    )
    assert drawn > 4 * held, (drawn, held)
    assert TINTS[3] in _fills(svg)


def test_the_lowlands_lines_are_looser_than_the_mountains():
    """LOWLANDS: the 200 m and 500 m lines simplified more than the level's, smoothed as much
    or more, their specks as large or larger left out, the mountains' classes the level's own
    (normal and fine levels)."""
    for level, (sigma, tolerance, least) in (("normal", LEVELS["normal"][1:4]), ("fine", FINE[1:4])):
        classes = dict(zip(THRESHOLDS, by_class(level, sigma, tolerance, least), strict=True))
        assert set(LOWLANDS[level]) == {200, 500}
        for low in (200, 500):
            own_sigma, own_tolerance, own_least = classes[low]
            assert own_sigma >= sigma and own_tolerance > tolerance and own_least >= least, (level, low)
        assert classes[200][1] > classes[500][1]
        assert all(classes[t] == (sigma, tolerance, least) for t in THRESHOLDS if t >= 1000)


def _side(polygons: list) -> float:
    """A class's sides' mean length, in hundredths of a degree (its points the fewer, the longer)."""
    length = points = 0.0
    for p in polygons:
        for r in p["r"]:
            ring = shapely.LinearRing(_points(r))
            length += ring.length
            points += len(_points(r))
    return length / points


@pytest.mark.parametrize("tile", ["e5n45", "w10n40"])  # the Alps and the Po's plain; Iberia's west
def test_a_mixed_tiles_lowland_line_holds_fewer_points_than_its_mountains(tile):
    """In a tile of plains and mountains, the 200 m line drawn on sides some three times as long
    as the 2,000 m line's (as long before LOWLANDS: some 1.5 times): the lowlands simplified
    more, the mountains as accurate as the level's tolerance draws them."""
    data = _fine_tile(tile)
    assert _side(data["l"][0]) >= 2.5 * _side(data["l"][3]), (_side(data["l"][0]), _side(data["l"][3]))


def test_a_tile_of_lowlands_alone_is_not_shipped_its_land_drawn_lowland():
    """A tile whose land lies all under 200 m (Lithuania's and Latvia's west, 20° E, 55° N) has
    no file and no entry: a regional map there reads no tile, and draws its land in the lowest
    class's tint (draw-land's fill, the land itself): under Šiauliai, never blank."""
    shapes, tree = _fine_land()
    box = shapely.box(20, 55, 25, 60)
    assert shapely.intersection(shapely.union_all([shapes[i] for i in tree.query(box)]), box).area > 5
    assert "e20n55" not in [t["f"] for t in _fine_index()["c"]]
    svg = compile_svg(
        '#map(countries: "Lithuania", frame: "Šiauliai County", cities: "Šiauliai", labels: false, elevation: true)'
    )
    lowest = tuple(int(TINTS[0][i : i + 2], 16) for i in (1, 3, 5))
    assert [c for _, c in _under_dots(svg)] == [lowest]
