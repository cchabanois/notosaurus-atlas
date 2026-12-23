"""notosaurus-atlas: its waters (seas, straits, canals, lakes) and rivers: found by any name,
drawn where they are, the small ones ringed, a river's course whole through its lakes and
reservoirs (atlas_typst: how a map is drawn here)."""

import itertools
import json
import re

import pytest
from atlas_typst import ROOT, Refused, atlas_folder, compile_svg, polygons, read_data
from map_helpers import _atlas_folder, _labels, _rings, _ways


@pytest.mark.parametrize(
    ("long", "short"),
    [
        ("mer Méditerranée", ("Méditerranée", "Mediterranean", "Mediterraneo", "Mediterrâneo")),
        ("Atlantic Ocean", ("Atlantique", "Atlantic", "Atlantik", "Atlántico", "Atlantico", "Atlântico")),
        ("Adriatic Sea", ("Adriatique", "Adria")),
        ("Caribbean Sea", ("Caraïbes", "Karibik", "mar do Caribe", "mar dei Caraibi")),
        ("English Channel", ("Manche", "Manica", "Ärmelkanal")),
    ],
)
def test_a_sea_by_its_short_name(long, short):
    """A sea or an ocean as a lesson writes it, short, in any of the page's languages
    ("Méditerranée" was refused, "mer Méditerranée" found): the same map."""
    maps = {compile_svg(f'#map(waters: ("{name}",), labels: false)') for name in (long, *short)}
    assert len(maps) == 1


def test_an_ocean_is_all_its_parts():
    """An ocean the atlas holds in parts (north and south) is all of them: a route across the
    North Pacific stays in it, the ocean drawn whole."""
    (way,) = _ways('(legend: "A", places: ("Shanghai", "océan Pacifique", "Los Angeles"))')
    assert min(y for _, y in way) > 15
    one = compile_svg('#map(waters: ("North Pacific Ocean",))')
    whole = compile_svg('#map(waters: ("océan Pacifique",))')
    assert len(re.findall(r'fill="#b5d2ec"', whole)) > len(re.findall(r'fill="#b5d2ec"', one))


def test_a_canal_is_a_water_drawn_where_it_is():
    """A canal the atlas knows (a sea route's, ways.cbor) is a water too, by any of its names:
    "canal de Suez" in `waters` stopped the figure ("no water called"), the AI then leaving it out."""
    folder, _ = _atlas_folder()
    canals = read_data(folder / "ways.cbor")["canals"]
    for canal in canals:
        maps = {compile_svg(f'#map(waters: ("{n}",), labels: false)') for n in canal["n"]}
        assert len(maps) == 1, canal["n"]
    assert compile_svg('#map(waters: ("canal de Kiel", "canal de Corinthe"))').startswith("<svg")


@pytest.mark.parametrize(
    ("names"),
    [
        ("détroit d'Ormuz", "Strait of Hormuz", "Straße von Hormus", "Estrecho de Ormuz", "stretto di Hormuz"),
        ("pas de Calais", "Strait of Dover", "Straße von Dover", "Paso de Calais", "Stretto di Dover"),
        ("détroit de Béring", "Bering Strait", "Beringstraße", "Estrecho de Bering", "Estreito de Bering"),
        ("Bouches de Bonifacio", "Strait of Bonifacio", "Bocche di Bonifacio", "Estreito de Bonifacio"),
        ("détroit de Gibraltar", "Strait of Gibraltar", "stretto di Gibilterra", "Estrecho de Gibraltar"),
    ],
)
def test_a_strait_by_its_name_in_every_language(names):
    """The sea's passages Natural Earth lacks (Hormuz, Dover, Bering, Bonifacio) or names in
    two languages only (Gibraltar): by their names in the page's languages (Wikidata's), one map."""
    maps = {compile_svg(f'#map(waters: ("{n}",), labels: false)') for n in names}
    assert len(maps) == 1


def test_every_water_has_its_sea_ways():
    """ways.cbor's waters are waters.cbor's, in its order: a passage added (a point) has the
    nodes a sea route passing it goes by (test_a_sea_route_goes_by_sea: through Hormuz)."""
    folder, _ = _atlas_folder()
    waters = read_data(folder / "waters.cbor")
    ways = read_data(folder / "ways.cbor")
    assert len(ways["waters"]) == len(waters)


def test_a_water_too_small_to_see_is_ringed_and_named_within():
    """A strait or a canal on a world map (less than 10pt across, or a point): a ring at its
    place, its name beside it within the frame; a sea seen whole has none."""
    svg = compile_svg(
        '#map(waters: ("détroit de Gibraltar", "canal de Suez", "détroit d\'Ormuz", "détroit de Malacca",'
        ' "canal de Panama"))',
    )
    assert _rings(svg) == 5
    width, height = (
        float(v) for v in re.search(r'fill="#e8f1f8"[^>]*d="M 0 0v ([\d.]+)h ([\d.]+)v', svg).groups()[::-1]
    )
    labels = _labels(svg)
    assert len(labels) == 5
    for x, y, w, h in labels:
        assert x >= 0 and y >= 0 and x + w <= width + 0.01 and y + h <= height + 0.01
    for a, b in itertools.combinations(labels, 2):
        assert a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]
    assert _rings(compile_svg('#map(countries: ("France",), waters: ("mer Méditerranée",))')) == 0


@pytest.mark.parametrize(
    ("written", "close"),
    [
        ("détroit de Gibraltare", "détroit de Gibraltar"),  # a letter too many
        ("golfe de Gascogn", "golfe de Gascogne"),
        ("détroit d'Hormouz", "Hormuz"),  # its own word a letter from the atlas's
    ],
)
def test_a_water_the_atlas_lacks_said_with_the_nearest_it_has(written, close):
    """A name the atlas lacks, written a letter or two from one it has: the figure stops
    naming it, for the AI to write it so; one far from all: "leave it out" only."""
    with pytest.raises(Refused, match=rf"no water called .{re.escape(written)}.*it has .*{close}"):
        compile_svg(f'#map(waters: ("{written}",))')
    with pytest.raises(Refused, match=r"no water called .Trifouille. in the atlas: leave it out"):
        compile_svg('#map(waters: ("Trifouille",))')


def test_the_passages_kept_as_listed():
    """tools/atlas-passages.json (what Wikidata gave, kept) holds tools/atlas.py's PASSAGES,
    in its order, each with its names and its point."""
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas_download

    kept = json.loads(atlas_download.PASSAGES_FILE.read_text(encoding="utf-8"))
    assert [p["title"] for p in kept] == [title for title, _ in atlas_download.PASSAGES]
    assert all(p["n"] and len(p["xy"]) == 2 for p in kept)


@pytest.mark.parametrize("water", ["mer des Laptev", "baie de Baffin"])
def test_the_arctic_waters_as_french_writes_them(water):
    """« mer des Laptev » and « baie de Baffin », as French writes them too (Natural Earth:
    « mer de Laptev », « mer de Baffin »)."""
    assert compile_svg(f'#map(pole: "north", waters: ("{water}",))').startswith("<svg")


@pytest.mark.parametrize(
    ("bare", "written"),
    [
        ("Tchad", ("lac Tchad", "Lake Chad", "lago Ciad")),
        ("Victoria", ("lac Victoria", "Lake Victoria", "Victoriasee", "lago Vitória")),
        ("Constance", ("lac de Constance", "lago di Costanza", "lago de Constanza")),
        ("Garde", ("lac de Garde", "lago di Garda")),
        ("Tibériade", ("lac de Tibériade",)),
        ("Baïkal", ("lac Baïkal",)),
        ("Titicaca", ("lac Titicaca", "lago Titicaca")),
        ("Ontario", ("lac Ontario", "lac d'Ontario")),
    ],
)
def test_a_lake_as_a_lesson_writes_it(bare, written):
    """Natural Earth names most lakes bare (« Tchad », « Victoria »), a lesson with its word for
    lake: « lac Tchad » was refused, « lac Léman » alone found (Natural Earth's own name). The
    same map either way."""
    maps = {compile_svg(f'#map(waters: ("{w}",), labels: false)') for w in (bare, *written)}
    assert len(maps) == 1


# The rivers whose course Natural Earth itself leaves cut (no Lake Centerline across the gap,
# no lake there): their pieces kept as it gives them
SOURCE_GAPS = {
    "Irrawaddy Delta", "Snake", "Columbia", "Tocantins", "Waal", "Drave", "Glomma", "Gange", "Wind", "Kura",
    "Malagarasi", "Kokemaen", "Mologa", "Hvítá", "Ahtavan", "Kokemäenjoki",
    # (the regional layers': pieces 0.2° to 0.9° apart, the San Juan two rivers of a name)
    "Nogoa", "Otoskwin", "Ouachita", "Puerco", "Saint-Joseph", "San Juan",
}  # fmt: skip


def _rivers_and_lakes():
    import shapely

    folder = atlas_folder()
    atlas = read_data(folder / "atlas.cbor")
    rivers = read_data(folder / "rivers.cbor")
    s = atlas["scale"]
    lakes = [g for lake in atlas["lakes"] for g in polygons(lake["r"], s)]
    lines = {
        i: shapely.MultiLineString([[(x / s, y / s) for x, y in line] for line in r["l"] if len(line) >= 2])
        for i, r in enumerate(rivers)
    }
    return rivers, lines, lakes


def _pieces(line, lakes, tree) -> int:
    """How many pieces a river's course is in, its lakes with it (each 0.05° around)."""
    import shapely

    near = [lakes[i] for i in tree.query(line.buffer(0.05))]
    whole = shapely.union_all([line.buffer(0.05), *(lake.buffer(0.05) for lake in near)])
    return len([g for g in shapely.get_parts(whole) if g.intersects(line)])


def test_a_river_has_no_hole_where_it_crosses_a_lake():
    """Natural Earth draws a river through a lake as a Lake Centerline, the atlas kept only its
    River lines: where the lake isn't drawn (the 1:50m lakes lack the reservoirs), a hole (the
    Volga in eight pieces, 900 km missing; the Tagus at Valdecañas and Entrepeñas). The 1:10m
    lakes of 100 km² or more drawn too, the centerline kept where no lake is drawn: every river
    one piece, its lakes with it, but those Natural Earth gives cut."""
    import shapely

    rivers, lines, lakes = _rivers_and_lakes()
    tree = shapely.STRtree(lakes)
    cut = {rivers[i]["n"][0] for i, line in lines.items() if _pieces(line, lakes, tree) > 1}
    assert cut <= SOURCE_GAPS, sorted(cut - SOURCE_GAPS)


def test_no_river_is_a_sliver_or_a_misspelt_piece_of_another():
    """Natural Earth's Lake Centerline of the Rhône through Lake Geneva is "Rhne": the bit of it
    left beside the drawn lake was a river of its own, "Rhne", 1 km long, offered by the demo's
    completion; Lake Ladoga's "Msta" 1 km too, two degrees from the Msta. Every river long
    enough to be drawn (TOLERANCE, 0.03°, the coordinates' rounding aside); its pieces one
    name, the one with all their letters (the Faxälven's centerlines "Faxa", the Kokemäenjoki's
    River "Kokemaen")."""
    rivers, lines, _ = _rivers_and_lakes()
    short = sorted(rivers[i]["n"][0] for i, line in lines.items() if line.length < 0.02)
    assert not short, short
    names = {n for r in rivers for n in r["n"]}
    assert not names & {"Rhne", "Ahtavan", "Faxa", "Kokemaen"}
    assert len([r for r in rivers if "rhone" in r["k"]]) == 1


@pytest.mark.parametrize(("key", "reservoirs"), [("volga", 9), ("tajo", 1), ("dnepr", 5), ("don", 1), ("kama", 4)])
def test_a_rivers_reservoirs_drawn_its_line_never_over_them(key, reservoirs):
    """The Volga with its reservoirs drawn (Rybinsk, Kuybyshev, Volgograd…), the Tagus with
    Valdecañas: the river's line stops at their shores, never drawn over the water."""
    import shapely

    rivers, lines, lakes = _rivers_and_lakes()
    (line,) = [lines[i] for i, r in enumerate(rivers) if key in r["k"]][:1]
    touching = [g for g in lakes if g.distance(line) < 0.05 and g.area * 111**2 * 0.6 > 50]
    assert len(touching) >= reservoirs
    assert line.intersection(shapely.union_all(lakes).buffer(-0.05)).length * 111 < 1  # (km over water)


def test_the_rivers_of_natural_earths_regional_layers_drawn_the_dry_ones_dashed():
    """The Murrumbidgee, Cooper Creek, the Milk: in Natural Earth's Australian and North
    American layers only, refused. Drawn now; a river that runs only in the rains (Cooper
    Creek) dashed, a river that always runs not."""
    svg = compile_svg('#map(countries: ("Australie",), rivers: ("Cooper Creek", "Murrumbidgee"), labels: false)')
    river = r'<path fill="none" stroke="#3b7dc4" stroke-width="1.1"[^>]*>'
    strokes = re.findall(river, svg)
    assert any("stroke-dasharray" in s for s in strokes) and any("stroke-dasharray" not in s for s in strokes)
    compile_svg('#map(rivers: ("Milk", "Cimarron", "Souris"))')


def test_a_river_found_by_its_name_in_every_language():
    """Natural Earth names most rivers in English alone: "Douro", "Dniestr", "Irtych" were
    refused ("no river called…"). Found now by Wikidata's names, in the page's language; those
    Natural Earth writes with accents ("Purús"), in their country's language ("Esil": the
    Ishim), cut in pieces (the Brahmaputra) or sharing their name (the Congo) too."""
    for river in (
        "Douro",
        "Dniestr",
        "Irtych",
        "Petchora",
        "Toungouska Inférieure",
        "Brahmapoutre",
        "Purus",
        "Iana",
        "Ichim",
        "Paraguay",
    ):
        compile_svg(f'#map(rivers: ("{river}",))')


def test_a_rivers_reservoirs_drawn_as_its_water():
    """The Tagus's reservoirs drawn as every lake (pale, outlined grey) on Spain's white: the
    river's line stopping at their shores read as a gap in it. A lake a river drawn ends at is
    drawn as that river's water, outlined in its blue as thick as its line; a lake no river
    drawn reaches as before."""
    river = 'stroke="#3b7dc4" stroke-width="1.1"'
    tagus = compile_svg('#map(countries: ("Spain", "Portugal"), rivers: ("Tagus",), labels: false)')
    rings = re.findall(r'<path fill="#b5d2ec"[^>]*>', tagus)
    assert rings and all(river in r for r in rings)
    bare = compile_svg('#map(countries: ("Spain", "Portugal"), labels: false)')
    assert 'fill="#b5d2ec"' not in bare


def test_a_river_ending_at_the_sea_natural_earth_draws_reaches_the_sea_the_map_draws():
    """Natural Earth's coast runs up a river's tidal reach, the river's line ending there; the
    coast the atlas draws closes that reach, the river ended inland: the Garonne 11 km short of the
    Gironde, no St. Lawrence between Cornwall and Quebec. Each drawn on along the middle of that
    water (rivers_to_sea), at both scales: the Garonne to the Bec d'Ambès, where the Gironde
    begins (Wikidata's Q2893412, 45.0417° N 0.60667° W: a few km at most); the St. Lawrence by
    Montreal and Trois-Rivières, the Ottawa joining it."""
    import math

    import shapely

    folder = atlas_folder()
    atlas = read_data(folder / "atlas.cbor")
    rivers = read_data(folder / "rivers.cbor")
    fine = read_data(folder / "fine" / "rivers.cbor")
    s = atlas["scale"]

    def lines(key: str, fine_lines: bool) -> shapely.MultiLineString:
        (i,) = [i for i, r in enumerate(rivers) if key in r["k"]][:1]
        found = (fine[i].get("l") if fine_lines else None) or rivers[i]["l"]
        return shapely.MultiLineString([[(x / s, y / s) for x, y in line] for line in found if len(line) >= 2])

    def city(key: str) -> shapely.Point:
        (c,) = [c for c in atlas["cities"] if key in c["k"]][:1]
        return shapely.Point(c["x"] / s, c["y"] / s)

    bec = shapely.Point(-0.60667, 45.0417)
    for fine_lines in (False, True):
        garonne = lines("garonne", fine_lines)
        end = min((shapely.Point(line.coords[-1]) for line in garonne.geoms), key=bec.distance)
        km = math.hypot((end.x - bec.x) * math.cos(math.radians(45)), end.y - bec.y) * 111
        assert km < 5, (fine_lines, km)
        st_lawrence = lines("saint laurent", fine_lines)
        # (the middle of the water: some 6 km from Montreal's point, the Bassin de La Prairie wide)
        for town in ("montreal", "trois rivieres"):
            assert st_lawrence.distance(city(town)) * 111 < 8, (fine_lines, town)
        assert lines("ottawa", fine_lines).distance(st_lawrence) * 111 < 1
