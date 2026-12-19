"""notosaurus-atlas: the land's elevation (`elevation: true`): its levels' data
(tools/atlas_elevation.py: classes nested, within the land, the ice apart, their sizes), the
tints a map draws on every projection, in black and white, beside what else colours the land,
and its legend in each language (atlas_typst: how a map is drawn here)."""

import sys

import cbor2
import pytest
import shapely
from atlas_typst import ROOT, Refused, _points, compile_svg, internals, land, read_data
from map_helpers import _atlas_folder, _fills

sys.path.insert(0, str(ROOT / "tools"))
from atlas_elevation import LEVELS, THRESHOLDS

# (draw.typ's: each class's tint, the lowest the land's own fill, and in black and white)
TINTS = ("#a8d38f", "#e4e7a2", "#f3d08c", "#dfa263", "#b97a4b", "#8c5639")
GREYS = ("#f4f4f4", "#e0e0e0", "#cacaca", "#b0b0b0", "#949494", "#767676")
# (the size a level's file may grow to, in bytes: a map reads it whole, or its cells near the frame)
MOST = {"coarse": 120_000, "medium": 450_000, "normal": 1_300_000}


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
    ("coarse", "degree", "found"),
    [(True, 20, "coarse"), (False, 4.5, "medium"), (False, 7, "medium"), (False, 26, "normal")],
)
def test_a_maps_level_by_its_scale(coarse, degree, found):
    """A wide frame draws the coarse level (its coast the coarse outlines'), a continent the
    medium one (a degree some 7 pt long or less on the page), a country the normal one."""
    m = f"(coarse: {str(coarse).lower()}, unit: {degree / 100}pt, s: 100)"
    assert internals(f"#metadata(elevation-level({m})) <found>") == found
