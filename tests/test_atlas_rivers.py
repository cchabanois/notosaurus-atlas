"""tools/atlas.py's rivers and lakes on made-up features (no sources needed): a river's Lake
Centerline kept where no lake is drawn, cut where one is; a 1:10m lake drawn when large and
not already among the 1:50m ones."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_names
import atlas_nature
import atlas_shapes


def _line(kind: str, *points) -> dict:
    return {
        "properties": {"name": "Riviera", "featurecla": kind},
        "geometry": {"type": "LineString", "coordinates": points},
    }


def _lake(x0, y0, x1, y1, name="") -> dict:
    ring = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
    return {"properties": {"name": name}, "geometry": {"type": "Polygon", "coordinates": [ring]}}


def test_a_lake_centerline_is_kept_where_no_lake_is_drawn():
    """A river through two reservoirs, one drawn (x 2 to 3), one not (x 5 to 6): its line runs
    on through the one not drawn, stops at the shores of the drawn one; it had holes at both."""
    features = [
        _line("River", (0, 0), (2, 0)),
        _line("Lake Centerline", (2, 0), (3, 0)),
        _line("River", (3, 0), (5, 0)),
        _line("Lake Centerline", (5, 0), (6, 0)),
        _line("River", (6, 0), (8, 0)),
    ]
    drawn = {"features": [_lake(2, -0.5, 3, 0.5)]}
    (river,) = atlas_nature.rivers({"features": features}, {"features": []}, drawn)
    xs = sorted(x / atlas_shapes.SCALE for line in river["l"] for x, _ in line)
    assert xs[0] == 0 and xs[-1] == 8
    assert not any(2.05 < x < 2.95 for x in xs)  # (never over the drawn lake)
    assert len(river["l"]) == 2  # (one line each side of it: none cut at 5 or 6)
    (before,) = atlas_nature.rivers({"features": features}, {"features": []}, {"features": []})
    assert len(before["l"]) == 1  # (no lake drawn: one line, the centerlines kept whole)


def _named(feature: dict, name: str, number: int, **more: str) -> dict:
    return feature | {"properties": feature["properties"] | {"name": name, "rivernum": number, **more}}


def test_a_centerline_whose_name_lost_letters_is_its_rivers():
    """Natural Earth names the Rhône's Lake Centerline through Lake Geneva "Rhne" (its "ô"
    lost), the River "Rhône": the piece left of it beside the drawn lake was a river of its own,
    "Rhne". A river feature whose name lost letters is the river it belongs to (its rivernum,
    touching it), named as it; one of another name ("Snake") or a word more ("North Fork
    Crow": another river) kept as it is."""
    features = [
        _named(_line("River", (0, 0), (2, 0)), "Rhône", 1, name_fr="Rhône"),
        _named(_line("Lake Centerline", (2, 0), (3.2, 0)), "Rhne", 1, name_en="Rhne"),
        _named(_line("River", (10, 0), (12, 0)), "Columbia", 2),
        _named(_line("Lake Centerline", (12, 0), (13, 0)), "Snake", 2),
        _named(_line("River", (20, 0), (22, 0)), "North Fork Crow", 3),
        _named(_line("River", (22, 0), (24, 0)), "Crow", 3),
    ]
    drawn = {"features": [_lake(2, -0.5, 3, 0.5)]}
    found = atlas_nature.rivers({"features": features}, {"features": []}, drawn)
    assert sorted(r["n"][0] for r in found) == ["Columbia", "Crow", "North Fork Crow", "Rhône", "Snake"]
    (rhone,) = [r for r in found if r["n"][0] == "Rhône"]
    assert "Rhne" not in rhone["n"]
    assert max(x for line in rhone["l"] for x, _ in line) / atlas_shapes.SCALE == 3.2


def test_a_river_too_short_to_draw_is_none():
    """A river shorter than the least a drawing keeps (TOLERANCE) is no river of its own: no
    map shows it (a River of 1 km Natural Earth gives beside Lake Ladoga, "Msta", two degrees
    from the Msta; a piece of a centerline a drawn lake left)."""
    features = [
        _named(_line("River", (0, 0), (0.02, 0)), "Stub", 1),
        _named(_line("River", (10, 0), (10.05, 0)), "Short", 2),
    ]
    found = atlas_nature.rivers({"features": features}, {"features": []}, {"features": []})
    assert [r["n"][0] for r in found] == ["Short"]


def test_a_large_lake_of_the_finer_scale_drawn_once():
    """A 1:10m lake of LAKE_LEAST km² or more drawn beside the 1:50m ones, unless it is one of
    them; a smaller one not."""
    coarse = {"features": [_lake(10, 10, 11, 11, "Known")]}
    fine = {
        "features": [_lake(10, 10, 11, 11, "Known"), _lake(20, 10, 21, 11, "Reservoir"), _lake(30, 10, 30.01, 10.01)]
    }
    drawn = atlas_nature.drawn_lakes(coarse, fine)
    assert [f["properties"]["name"] for f in drawn["features"]] == ["Known", "Reservoir"]


def _reservoir(x0, y0, x1, y1, name="", year=None, item=None) -> dict:
    lake = _lake(x0, y0, x1, y1, name)
    lake["properties"] |= {"featurecla": "Reservoir", "year": year if year is not None else -99}
    if item:
        lake["properties"]["wikidataid"] = item
    return lake


def test_a_reservoir_has_its_year_a_natural_lake_none():
    """A reservoir's year: Natural Earth's; a 1:50m one's, its 1:10m lake's (no year there);
    else Wikidata's. A lake, a reservoir of no year, one Wikidata calls a natural lake only (a
    lake a dam raised: Imandra, Manapouri): none, drawn on every map."""
    coarse = {"features": [_reservoir(10, 10, 11, 11, "Coarse"), _lake(40, 10, 41, 11, "Natural")]}
    fine = {
        "features": [
            _reservoir(10, 10, 11, 11, "Coarse", 1956),
            _reservoir(20, 10, 21, 11, "Dated", 1937),
            _reservoir(30, 10, 31, 11, "Wikidata's", item="Q1"),
            _reservoir(50, 10, 51, 11, "Raised", 1963, item="Q2"),
            _reservoir(60, 10, 61, 11, "Unknown"),
        ]
    }
    facts = {"Q1": {"t": ["Q131681"], "y": 1970}, "Q2": {"t": ["Q23397"], "y": None}}
    drawn = atlas_nature.drawn_lakes(coarse, fine, facts)
    years = {f["properties"]["name"]: f["properties"].get("_year") for f in drawn["features"]}
    assert years == {
        "Coarse": 1956,
        "Natural": None,
        "Dated": 1937,
        "Wikidata's": 1970,
        "Raised": None,
        "Unknown": None,
    }
    assert [r.get("y") for r in atlas_nature.lake_rings(drawn)] == [1956, None, 1937, 1970, None, None]
    assert atlas_nature.reservoir_items(coarse, fine) == ["Q1", "Q2"]


def test_a_rivers_course_through_a_reservoir_kept_with_its_year():
    """The river stops at a reservoir's shores (the map draws it); its course through it kept
    with its year ("h"): a past map before it draws the river there, never a hole."""
    features = [
        _line("River", (0, 0), (2, 0)),
        _line("Lake Centerline", (2, 0), (3, 0)),
        _line("River", (3, 0), (5, 0)),
    ]
    drawn = {"features": [{**_lake(2, -0.5, 3, 0.5), "properties": {"name": "", "_year": 1956}}]}
    (river,) = atlas_nature.rivers({"features": features}, {"features": []}, drawn)
    assert not any(2.05 < x / atlas_shapes.SCALE < 2.95 for line in river["l"] for x, _ in line)
    ((under),) = river["h"]
    assert under["y"] == 1956
    xs = sorted(x / atlas_shapes.SCALE for line in under["l"] for x, _ in line)
    assert xs[0] <= 2.05 and xs[-1] >= 2.95
    # (a lake of no year: no course kept)
    (plain,) = atlas_nature.rivers({"features": features}, {"features": []}, {"features": [_lake(2, -0.5, 3, 0.5)]})
    assert "h" not in plain


def test_a_rivers_wikidata_label_short_on_the_map():
    """Wikidata labels a river with a word for river, or what tells it apart: on the map its
    name alone, unless its English name has that word."""
    assert atlas_nature.short_river("fleuve Columbia", "Columbia") == "Columbia"
    assert atlas_nature.short_river("Rio Ob", "Ob") == "Ob"
    assert atlas_nature.short_river("Río Irtich", "Irtysh") == "Irtich"
    assert atlas_nature.short_river("Columbia River", "Columbia") == "Columbia"
    assert atlas_nature.short_river("rivière Gila", "Gila") == "Gila"
    assert atlas_nature.short_river("Lurio (Fluss)", "Lúrio") == "Lurio"
    assert atlas_nature.short_river("Rio Grande", "Rio Grande") == "Rio Grande"


def test_a_river_named_in_the_languages_it_lacks_by_wikidata():
    """Natural Earth's world rivers have their English name alone (the Irtysh, the Duero): the
    names of Wikidata's watercourse added for the languages it lacks, its own kept; its whole
    labels found too; a river Wikidata has no item for as before."""
    river = {"n": ["Irtysh"], "k": ["irtysh"], "ln": [-1, 0, -1, -1, -1, -1], "b": [6000, 4600, 7400, 6100], "l": []}
    other = {"n": ["Nowhere"], "k": ["nowhere"], "ln": [-1, 0, -1, -1, -1, -1], "b": [0, 0, 100, 100], "l": []}
    labels = {
        atlas_nature.river_key(river): {
            "q": "Q128102",
            "fr": "Irtych",
            "en": "Irtysh",
            "es": "Río Irtich",
            "de": "Irtysch",
        },
        atlas_nature.river_key(other): {"q": None},
    }
    named, same = atlas_nature._named_rivers([river, other], labels)
    by = {
        lang: named["n"][j] if j >= 0 else None for lang, j in zip(atlas_names.CLDR_LANGUAGES, named["ln"], strict=True)
    }
    assert by == {"fr": "Irtych", "en": "Irtysh", "de": "Irtysch", "es": "Irtich", "it": None, "pt": None}
    assert {"irtych", "rio irtich"} <= set(named["k"])
    assert same is other and river["n"] == ["Irtysh"]  # (its input untouched: a step's)


def test_a_river_natural_earth_names_after_the_one_it_joins_cut_and_named(monkeypatch):
    """Natural Earth draws the Paraguay as the Paraná's longest stem, named Paraná, from the Río
    de la Plata up to the Mato Grosso: "Paraguay" in rivers refused ("a country"). Cut where it
    joins (RIVER_PARTS), its course upstream named its own; another feature of the name from
    the same join (the upper Paraná) untouched."""
    monkeypatch.setattr(atlas_nature, "RIVER_PARTS", [("Main", (2, 0), (2, 3), "Tributary")])
    stem = {
        "properties": {"name": "Main", "featurecla": "River"},
        "geometry": {"type": "MultiLineString", "coordinates": [[(2, 5), (2, 2), (2, 0)], [(2, 0), (2, -5)]]},
    }
    other = {
        "properties": {"name": "Main", "featurecla": "River"},
        "geometry": {"type": "LineString", "coordinates": [(2, 0), (8, 1)]},
    }
    found = {r["n"][0]: r for r in atlas_nature.rivers({"features": [stem, other]}, {"features": []})}
    assert set(found) == {"Main", "Tributary"}
    ys = sorted(y / atlas_shapes.SCALE for line in found["Tributary"]["l"] for _, y in line)
    assert ys[0] == 0 and ys[-1] == 5
    xs = sorted(x / atlas_shapes.SCALE for line in found["Main"]["l"] for x, _ in line)
    assert xs[-1] == 8 and not any(
        y / atlas_shapes.SCALE > 0.01 and x / atlas_shapes.SCALE < 2.01 for line in found["Main"]["l"] for x, y in line
    )


def test_a_river_looked_for_without_its_accents():
    """Natural Earth writes "Purús", "Tom’"; Wikidata "Purus River", "Tom": each looked for as
    written and without its accents and apostrophes, with " River" too."""
    assert atlas_nature.river_variants("Purús") == ["Purus", "Purus River", "Purús", "Purús River"]
    assert "Tom River" in atlas_nature.river_variants("Tom’")


def test_a_river_among_several_of_its_name_the_best_known():
    """Several watercourses of a river's name near it (the Congo and Angolan streams called
    Congo): the one far better known (its Wikipedias), else the nearest to its line by far."""
    import shapely

    line = shapely.LineString([(13, -6), (25, 0)])
    points = {"Q3503": [(12.45, -6.07)], "Q1": [(19, -3.1)], "Q2": [(30, 10)]}
    assert atlas_nature.chosen_river(["Q3503", "Q1"], points, {"Q3503": 150, "Q1": 0}, line) == "Q3503"
    assert atlas_nature.chosen_river(["Q1", "Q2"], points, {}, line) == "Q1"  # (unknown both: the nearest)
    assert (
        atlas_nature.chosen_river(["Q3503", "Q1"], points, {"Q3503": 2, "Q1": 1}, line) == "Q1"
    )  # (neither known by far)
    points["Q4"] = [(19.2, -2.8)]
    assert atlas_nature.chosen_river(["Q1", "Q4"], points, {}, line) is None  # (neither by far: none)


def _river_line(name: str, kind: str, *points, **names) -> dict:
    return {
        "properties": {"name": name, "featurecla": kind, **{f"name_{k}": v for k, v in names.items()}},
        "geometry": {"type": "LineString", "coordinates": points},
    }


def test_the_regional_rivers_the_worlds_layer_lacks():
    """Natural Earth's world layer lacks the Milk, the Murrumbidgee, Cooper Creek: its North
    American and Australian layers have them. Each river the world's has not near it of its
    name taken (another of the name elsewhere, South Carolina's Cooper, kept apart), North
    America's only from REGIONAL_LEAST km; one dry but in the rains flagged (drawn dashed),
    its names without their word for river ("Georgina River": Georgina)."""
    world = {"features": [_river_line("Same", "River", (0, 0), (5, 0))]}
    north_america = {
        "features": [
            _river_line("Same", "River", (0, 0.5), (5, 0.5)),  # (the world's: left out)
            _river_line("Long", "River", (0, 40), (4, 40)),
            _river_line("Fork", "River", (10, 40), (10.5, 40)),  # (some 40 km: left out)
        ]
    }
    australia = {
        "features": [
            _river_line("Same", "River (Intermittent)", (140, -27), (142, -26), en="Same Creek"),
            _river_line(
                "Georgina", "River (Intermittent)", (138, -23), (139, -21), en="Georgina River", es="Río Georgina"
            ),
        ]
    }
    found = atlas_nature.regional_rivers({"features": []}, north_america, australia, world)["features"]
    names = [f["properties"]["name"] for f in found]
    assert names == ["Long", "Same", "Georgina"]
    georgina = found[2]["properties"]
    assert georgina["featurecla"] == "River" and georgina["_intermittent"]
    assert georgina["name_en"] == "Georgina" and georgina["name_es"] == "Georgina"
    (river,) = [r for r in atlas_nature.rivers({"features": []}, {"features": found[2:]}) if r["n"][0] == "Georgina"]
    assert river["i"] == 1


def test_a_river_ending_at_a_sea_the_map_draws_as_land_drawn_on_to_the_sea():
    """Natural Earth's coast runs up a river's tidal reach, its line ending there (the Garonne at
    Bordeaux); the coast a map draws closes that reach, the river ending inland. Its line is drawn
    on along the middle of that water to the coast drawn; a tributary ending in the same water
    joins it there, never running beside it to the sea; a river ending far from it, as it was."""
    # (the land, 4° across, a channel of the sea 0.01° wide running in from its east side to its
    # middle: the coast at 1:10m; the map draws the land whole, the channel closed)
    land = [[0, 0], [4, 0], [4, 1.995], [2, 1.995], [2, 2.005], [4, 2.005], [4, 4], [0, 4], [0, 0]]
    countries_10m = {"features": [{"properties": {}, "geometry": {"type": "Polygon", "coordinates": [land]}}]}
    countries = {"XXX": {"r": [[[0, 0], [400, 0], [400, 400], [0, 400]]]}}
    main = {"n": ["Main"], "l": [[[50, 200], [200, 200]]], "b": [50, 200, 200, 200]}
    tributary = {"n": ["Tributary"], "l": [[[300, 50], [300, 199]]], "b": [300, 50, 300, 199]}
    inland = {"n": ["Inland"], "l": [[[50, 50], [100, 100]]], "b": [50, 50, 100, 100]}
    out = atlas_nature.rivers_to_sea([main, tributary, inland], countries_10m, countries, {}, [])
    (line,) = out[0]["l"]
    assert line[0] == [50, 200] and line[-1][0] >= 395 and all(abs(y - 200) <= 1 for _, y in line)
    assert out[0]["b"][2] >= 395  # (its box with it)
    (joined,) = out[1]["l"]
    assert abs(joined[-1][0] - 300) <= 1 and abs(joined[-1][1] - 200) <= 1, joined
    assert out[2] == inland
    # (the map drawing the channel: nothing to draw on)
    channel = [[0, 0], [400, 0], [400, 199], [199, 199], [199, 201], [400, 201], [400, 400], [0, 400]]
    open_sea = {"XXX": {"r": [channel]}}
    assert atlas_nature.rivers_to_sea([main], countries_10m, open_sea, {}, [])[0] == main
