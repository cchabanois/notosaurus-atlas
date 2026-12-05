"""notosaurus-atlas: its map function (lib.typ) on its data: places found by any name, history's
places, what the atlas lacks, groups, routes and flows, polar maps, labels placed; a past year
left to notosaurus-atlas-history (test_history) (atlas_typst: how a map is drawn here)."""

import io
import itertools
import json
import re

import pytest
from atlas_typst import ROOT, VERSION, Refused, atlas_folder, compile_svg, internals, land, polygons, read_data, to_png


def test_a_map_finds_its_places_by_any_name():
    """A country by its name in any of the page's languages, or its code: the same map; a city
    as the lesson writes it ("Séville", "Seville"): the same dot."""
    maps = {
        compile_svg(f'#map(countries: ("{country}",), cities: ("{city}",), labels: false)')
        for country, city in (("Espagne", "Séville"), ("Spain", "Seville"), ("ESP", "SEVILLE"))
    }
    assert len(maps) == 1


@pytest.mark.parametrize(
    ("code", "names"),
    [
        ("CHN", ("Chine", "China", "Cina")),  # Natural Earth's French one: "République populaire de Chine"
        ("USA", ("United States", "Stati Uniti", "EUA", "USA", "EE. UU.")),
        ("CZE", ("République tchèque", "Tschechische Republik", "Cechia", "Tchéquia")),
        ("VNM", ("Vietnã", "Vietnam")),
        ("IRN", ("Irã", "Iran")),
        ("SAU", ("Arabia Saudí", "Arabie saoudite")),
    ],
)
def test_a_country_by_its_usual_name_in_every_language(code, names):
    """A country by the name a lesson gives it in any of the page's languages (CLDR's usual
    ones): the same map as by its code ("Chine" was refused, "China" found)."""
    maps = {compile_svg(f'#map(countries: ("{name}",))') for name in (code, *names)}
    assert len(maps) == 1


def test_a_country_natural_earth_codes_otherwise_than_iso():
    """South Sudan: Natural Earth's SDS, ISO's SSD (its towns', Juba's): "SSD" refused, Juba in
    no country, not in the atlas. Each country found by its ISO code too; its towns its own;
    Juba its capital (Natural Earth marks none of South Sudan's)."""
    for code in ("SSD", "ESH", "PSE", "ALA"):
        compile_svg(f'#map(countries: ("{code}",))')
    compile_svg('#map(countries: ("SSD",), cities: ("Juba", "Malakal"))')
    folder, _ = _atlas_folder()
    (juba,) = [c for c in read_data(folder / "atlas.cbor")["cities"] if "juba" in c["k"]]
    assert juba["c"] == "SDS" and juba["cap"]


def test_a_two_letter_code_is_its_own_country_alone():
    """« RU », the United Kingdom's short name in Spanish (CLDR), was one of its keys, Russia's
    code too: "RU" drew the United Kingdom, "Moscou, RU" and Russia's largest city each
    (`each: true`, "Moscow, RU") were refused. Each country's two-letter code is its key and
    no other's."""
    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    owners: dict[str, set[str]] = {}
    for code, country in countries.items():
        for key in country["k"]:
            owners.setdefault(key, set()).add(code)
    shared = {
        key: held
        for code, country in countries.items()
        for key in country["k"]
        if len(key) == 2 and key.isalpha() and (held := owners[key]) != {code}
    }
    assert not shared
    assert compile_svg('#map(countries: ("RU",))') == compile_svg('#map(countries: ("Russie",))')
    compile_svg('#map(cities: ("Moscou, RU",))')
    compile_svg('#map(countries: ("Russie", "Royaume-Uni"), cities: (largest: 1, each: true))')


@pytest.mark.parametrize(
    ("place", "lon", "lat", "country", "town"),
    [
        ("Simferopol", 34.10, 44.95, "UKR", "simferopol"),  # Crimea: Russia's in Natural Earth
        ("Sevastopol", 33.52, 44.60, "UKR", "sevastopol"),
        ("Laâyoune", -13.20, 27.15, "SAH", "laayoune"),  # Western Sahara, Morocco's side of the berm
        ("Smara", -11.66, 26.74, "SAH", "smara"),
        ("Dakhla", -15.95, 23.70, "SAH", None),
        ("Katzrin", 35.69, 32.99, "SYR", None),  # the Golan Heights
        ("East Jerusalem", 35.235, 31.785, "PSX", None),
        ("West Jerusalem", 35.20, 31.77, "ISR", "jerusalem"),
        ("Agadir", -9.60, 30.42, "MAR", None),
    ],
)
def test_a_land_is_the_country_the_un_recognise_it_to(place, lon, lat, country, town):
    """Natural Earth draws who holds a land: Crimea Russia's, Western Sahara Morocco's up to
    the berm, the Golan and East Jerusalem Israel's. A lesson draws them as the UN recognise
    them (tools/atlas.py's RECOGNISED): the land, its towns and its regions that country's."""
    import shapely

    folder, _ = _atlas_folder()
    atlas = read_data(folder / "atlas.cbor")
    point = shapely.Point(lon, lat)
    held = [code for code, c in atlas["countries"].items() if c.get("r") and land(c["r"]).contains(point)]
    assert held == [country], place
    if town:
        (found,) = [c for c in atlas["cities"] if town in c["k"]]
        assert found["c"] == country, place


def test_a_country_s_regions_where_the_un_recognise_them():
    """Crimea's two regions Ukraine's (Russia's in Natural Earth), Quneitra Syria's with the
    Golan, Morocco's regions short of Western Sahara."""
    regions = lambda code: read_data(_atlas_folder()[0] / f"regions/{code}.cbor")  # noqa: E731
    keys = lambda data: {k for u in data["units"] for k in u["k"]}  # noqa: E731
    assert {"ua 43", "ua 40"} <= keys(regions("UKR"))
    assert not {"ua 43", "ua 40"} & keys(regions("RUS"))
    import shapely

    golan = shapely.Point(35.69, 32.99)
    (quneitra,) = [u for u in regions("SYR")["units"] if "sy qu" in u["k"]]
    assert land(quneitra["r"]).contains(golan)
    assert not any(land(u["r"]).contains(shapely.Point(-13.20, 27.15)) for u in regions("MAR")["units"])
    compile_svg('#map(countries: ("Ukraine",), regions: ("UA-43", "UA-40"))')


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
    import atlas

    kept = json.loads(atlas.CAPITALS_FILE.read_text(encoding="utf-8"))
    assert len(kept) >= 240
    assert all(isinstance(c, list) and all(len(x) in (2, 4) for x in c) for c in kept.values())


@pytest.mark.parametrize(
    ("today", "former"),
    [
        (None, ("Constantinople", "Konstantinopel", "Costantinopoli", "Constantinopla")),  # its old town
        (None, ("Lutèce", "Lutetia", "Lutezia", "Lutécia")),
        ("Saint-Pétersbourg", ("Leningrad", "Léningrad", "Petrograd", "Leningrado")),
        ("Volgograd", ("Stalingrad", "Stalingrado")),
        ("Pékin", ("Peking", "Pequim", "Pechino")),
    ],
)
def test_a_city_by_a_former_name(today, former):
    """A city as a history lesson names it, by its name of then in any of the page's languages:
    one dot whatever the language, today's city's when it is only renamed (Leningrad), the old
    town's when it is a place of its own (Constantinople, Lutèce: Wikidata's)."""
    dot = lambda name: compile_svg(f'#map(cities: ("{name}",), labels: false)')  # noqa: E731
    dots = {dot(name) for name in former}
    assert len(dots) == 1 and (today is None or dots == {dot(today)})


def test_the_cities_a_school_atlas_names():
    """Besides each country's capital and its most populated: every first-level division's
    capital (Rennes, a région's; Turku; Sacramento, a state's), a country's other capitals
    (The Hague, Kyoto) and every city of 100,000 people or more (Bonn): a lesson's
    cities were refused, left out of its map."""
    body = '#map(countries: ("France", "Germany"), cities: ("Paris", "Rennes", "Bonn"), labels: false)'
    assert compile_svg(body).startswith("<svg")
    for name in ("Turku", "Sacramento", "The Hague", "Kyoto"):
        assert compile_svg(f'#map(cities: ("{name}",), labels: false)').startswith("<svg"), name


def test_the_places_of_history_lessons_found():
    """Places of history lessons Natural Earth lacks (Aix-la-Chapelle, Cordoue, Troie, Verdun,
    Austerlitz, Ðiện Biên Phủ…), by their names in the page's languages."""
    for name in (
        "Aix-la-Chapelle",
        "Aquisgrán",
        "Aachen",
        "Cordoue",
        "Córdoba",
        "Troie",
        "Troy",
        "Verdun",
        "Austerlitz",
        "Diên Biên Phu",
        "La Mecque",
        "Mekka",
        "Tenochtitlan",
        "Wittenberg",
        "Canterbury",
    ):
        assert compile_svg(f'#map(cities: ("{name}",))').startswith("<svg"), name


def test_a_place_of_history_before_its_namesakes():
    """Two places of one name: a lesson's map with no country chooses the place of history
    (Cordoue in Spain, not Argentina's Córdoba; Waterloo in Belgium), a map of a country its
    own (Argentina's); a name only Spain's ("Cordoue") on Argentina's map refused, its
    country said after a comma drawn."""
    dot = lambda body: compile_svg(body)  # noqa: E731
    assert dot('#map(cities: ("Cordoue",), labels: false)') == dot('#map(cities: ("Córdoba",), labels: false)')
    assert dot('#map(countries: ("Espagne",), cities: ("Córdoba",), labels: false)') == dot(
        '#map(countries: ("Espagne",), cities: ("Cordoue",), labels: false)'
    )
    argentina = dot('#map(countries: ("Argentine",), cities: ("Córdoba",), labels: false)')
    with pytest.raises(Refused, match=r'"Cordoue, ES" if that one is meant'):
        dot('#map(countries: ("Argentine",), cities: ("Cordoue",), labels: false)')
    assert argentina != dot('#map(countries: ("Argentine",), cities: ("Cordoue, ES",), labels: false)')
    assert dot('#map(countries: ("Belgique",), cities: ("Waterloo",), labels: false)') == dot(
        '#map(countries: ("Belgique",), cities: ("Waterloo",), labels: false)'
    )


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


def test_a_place_the_atlas_lacks_said_never_guessed():
    """A city the atlas doesn't have (not a capital nor among its country's largest): the
    figure stops, saying so, for the AI to leave it out; never a dot placed by guess."""
    with pytest.raises(Refused, match=r"no city called .Trifouilly."):
        compile_svg('#map(countries: ("France",), cities: ("Trifouilly",))')
    with pytest.raises(Refused, match=r"no country called .Atlantide."):
        compile_svg('#map(countries: ("Atlantide",))')


def test_a_map_finds_rivers_reliefs_waters_and_regions_by_any_name():
    """A river, a relief, a water and a region by their names in the page's languages (the
    rivers Natural Earth names in English only too: "Rhin"), drawn the same."""
    cases = {
        "rivers": ("Rhin", "Rhine", "Rhein"),
        "reliefs": ("Alpes", "Alps", "Alpi"),
        "waters": ("Manche", "English Channel"),
        "regions": ("Californie", "California"),
    }
    for layer, written in cases.items():
        country = "États-Unis" if layer == "regions" else "France"
        maps = {compile_svg(f'#map(countries: ("{country}",), {layer}: ("{w}",), labels: false)') for w in written}
        assert len(maps) == 1, layer


def test_a_map_frames_what_it_is_asked_and_names_it():
    """Without a country, a river is the map (the Danube, Germany to the Black Sea); a sea
    beside the countries framed is named in the frame (the Atlantic beside France)."""
    danube = compile_svg('#map(rivers: ("Danube",))')
    france = compile_svg('#map(countries: ("France",))')
    assert danube != france
    with_sea = compile_svg('#map(countries: ("France",), waters: ("océan Atlantique",))')
    assert len(re.findall(r"<use|<path", with_sea)) > len(re.findall(r"<use|<path", france))  # its name's glyphs


def test_a_region_needs_its_country_and_a_name_the_atlas_has():
    with pytest.raises(Refused, match=r"put it in countries"):
        compile_svg('#map(regions: ("Bretagne",))')
    with pytest.raises(Refused, match=r"no region called .Atlantis."):
        compile_svg('#map(countries: ("France",), regions: ("Atlantis",))')
    with pytest.raises(Refused, match=r"no river called .Trifouille."):
        compile_svg('#map(countries: ("France",), rivers: ("Trifouille",))')


def test_a_region_too_small_to_see_is_circled():
    """Rhode Island, or Hawaii's islands beside the whole United States: a circle around it
    (its colour alone wouldn't show); Texas, seen, has none."""
    for state, circled in (("Rhode Island", True), ("Hawaï", True), ("Texas", False)):
        svg = compile_svg(f'#map(countries: ("USA",), regions: ("{state}",), labels: false)')
        assert ("#d9822b" in svg) == circled, state


def test_the_atlas_folds_names_as_typst_does():
    """tools/atlas.py and the map function fold a name the same way (one table of marked
    letters, in the atlas): a city found with its marks and ligatures, or without."""
    for written, plain in (("Łódź", "Lodz"), ("Saint-Pétersbourg", "saint petersbourg"), ("Kraków", "KRAKOW")):
        country = "Russie" if written.startswith("Saint") else "Pologne"
        a, b = (
            compile_svg(f'#map(countries: ("{country}",), cities: ("{w}",), labels: false)') for w in (written, plain)
        )
        assert a == b, written


def test_the_places_of_history_kept_as_listed():
    """tools/atlas-history.json (what Wikidata gave, kept: the same atlas whatever day it is
    made) holds tools/atlas.py's HISTORY, in its order: a place added or removed without
    --refresh-history shows here, not at the next build."""
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas

    kept = json.loads(atlas.HISTORY_FILE.read_text(encoding="utf-8"))
    assert [p["title"] for p in kept] == [title for title, _ in atlas.HISTORY]
    assert all(p["n"] and len(p["xy"]) == 2 for p in kept)


def _fills(svg: str) -> list[str]:
    """The colours a map fills its shapes with (its text's black left out: the legend's)."""
    return [f for f in re.findall(r'fill="(#[0-9a-f]{6})"', svg) if f != "#000000"]


def test_groups_coloured_one_colour_each_with_a_legend():
    """Countries coloured by group (alliances, a union's members by year): each group its own
    colour, a key under the map in it; the same countries alone in `countries` have neither."""
    entente = '(legend: "Entente", countries: ("France", "Royaume-Uni"))'
    alliance = '(legend: "Alliance", countries: ("Allemagne", "Italie"))'
    grouped = compile_svg(f"#map(groups: ({entente}, {alliance}), labels: false)")
    plain = compile_svg('#map(countries: ("France", "Royaume-Uni", "Allemagne", "Italie"), labels: false)')
    tints = set(_fills(grouped)) - set(_fills(plain))
    assert len(tints) == 2  # one colour a group, nothing else new
    # The legend: the groups' names written under the map (another name, another drawing)
    renamed = compile_svg(f"#map(groups: ({entente.replace('Entente', 'Triple-Entente')}, {alliance}), labels: false)")
    assert renamed != grouped
    height = lambda svg: float(re.search(r'height="([\d.]+)pt"', svg).group(1))  # noqa: E731
    assert height(grouped) > height(plain)


def test_groups_all_framed():
    """The frame holds every group (France's and Japan's): each drawn in its colour, not
    only its key in the legend."""
    svg = compile_svg('#map(groups: ((legend: "A", countries: ("France",)), (legend: "B", countries: ("Japon",))))')
    plain = set(_fills(compile_svg('#map(countries: ("France", "Japon"))')))
    tints = [f for f in _fills(svg) if f not in plain]
    assert len(set(tints)) == 2 and all(tints.count(t) >= 2 for t in set(tints))  # a country and its key


def test_a_country_far_larger_than_the_groups_framed_near_them():
    """Russia beside France and Germany: the map framed on them and Russia's part nearest,
    not to the Pacific (Paris and Berlin wide apart), Russia's own map whole."""
    svg = compile_svg(
        '#map(groups: ((legend: "A", countries: ("France", "Allemagne")), (legend: "B", countries: ("Russie",))), '
        'cities: ("Paris", "Berlin"), labels: false)',
    )
    dots = [float(x) for x in re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\(([\d.]+) ', svg)]
    width = float(re.search(r'width="([\d.]+)pt"', svg).group(1))
    assert len(dots) == 2 and abs(dots[0] - dots[1]) > width / 10


def test_a_region_coloured_in_a_group():
    """A group of regions (China's west), their country shown: drawn in the group's colour."""
    svg = compile_svg('#map(countries: ("Chine",), groups: ((legend: "Ouest", regions: ("Tibet", "Xinjiang")),))')
    plain = set(_fills(compile_svg('#map(countries: ("Chine",))')))
    assert len({f for f in _fills(svg) if f not in plain}) == 1


@pytest.mark.parametrize(
    ("groups", "said"),
    [
        ('((legend: "A", countries: ("Atlantide",)),)', r"no country called .Atlantide."),
        ('((legend: "A", countries: ("France",)), (legend: "B", countries: ("France",)))', r"is in two groups"),
        ('((legend: "A"),)', r"holds no country nor region"),
        ('(("France",),)', r"a group is \(legend"),
        ('((legend: "A", countries: ("France",), color: red),)', r"not .color."),
        ("(" + '(legend: "A", countries: ("France",)),' * 9 + ")", r"at most 8 groups"),
    ],
)
def test_a_group_wrongly_written_said(groups, said):
    """A group the map can't draw stops the figure, saying why, for the AI to write it again;
    never guessed."""
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map(groups: {groups})")


def _atlas_folder():
    """The atlas package as Typst reads it (unpacked), and its version."""
    return atlas_folder(), VERSION


def _query(function: str, items: tuple[str, ...], what: str) -> list:
    """What the atlas's `function` (read-routes, read-flows) finds for `items`, `what` taken
    from each (a Typst expression of `r`)."""
    data = f"preview/notosaurus-atlas/{VERSION}/"
    return internals(
        f"#let found = {function}(("
        + "".join(r + "," for r in items)
        + f'), (), cbor("{data}ways.cbor"), cbor("{data}waters.cbor"), cbor("{data}reliefs.cbor"))\n'
        f"#metadata(found.map(r => {what})) <found>\n"
    )


def _ways(*routes: str) -> list[list[tuple[float, float]]]:
    """Each route's way (its points, in degrees) as the map function finds it."""
    return [[(x / 100, y / 100) for x, y in way] for way in _query("read-routes", routes, "r.way")]


def _land():
    """The atlas's land as a sea route sees it: its countries, islands too small to be in the
    way left out (tools/atlas.py, SEA_ISLAND), a turn east and west too."""
    import sys

    import shapely
    import shapely.affinity

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas

    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    world = land([r for c in countries.values() for r in c["r"]])
    # (a land's holes water: its lakes, a sea a closed passage leads into, the Black Sea)
    parts = [g for g in getattr(world, "geoms", [world]) if g.area >= atlas.SEA_ISLAND]
    whole = shapely.union_all(parts)
    return shapely.union_all([shapely.affinity.translate(whole, dx) for dx in (-360, 0, 360)])


@pytest.mark.parametrize(
    ("route", "check"),
    [
        # Round Africa when no canal is named (Vasco da Gama's), through Suez when it is
        ('(legend: "A", places: ("Lisbonne", "Calicut"))', lambda way: min(y for _, y in way) < -34),
        ('(legend: "A", places: ("Lisbonne", "canal de Suez", "Calicut"))', lambda way: min(y for _, y in way) > 0),
        # A port at a canal's mouth opens it, leaving or coming
        ('(legend: "A", places: ("Singapour", "Suez", "Rotterdam"))', lambda way: min(y for _, y in way) > 0),
        ('(legend: "A", places: ("Rotterdam", "Suez"))', lambda way: min(y for _, y in way) > 25),
        # Through the straits (Gibraltar, the Dardanelles and the Bosporus; the Danish ones)
        ('(legend: "A", places: ("Marseille", "Odessa"))', lambda way: True),
        ('(legend: "A", places: ("Rotterdam", "Saint-Pétersbourg"))', lambda way: True),
        # Through a passage the atlas has as a point (Hormuz: Wikidata's), by it
        (
            '(legend: "A", places: ("Basra", "détroit d\'Ormuz", "Bombay"))',
            lambda way: any(abs(x - 56.5) + abs(y - 26.6) < 1.5 for x, y in way),
        ),
        # Across the Pacific, not round the world; never through the Arctic's ice
        (
            '(legend: "A", places: ("Shanghai", "Los Angeles"))',
            lambda way: max(x for x, _ in way) - min(x for x, _ in way) < 180,
        ),
        ('(legend: "A", places: ("Rotterdam", "Shanghai"))', lambda way: max(y for _, y in way) < 66.5),
    ],
)
def test_a_sea_route_goes_by_sea(route, check):
    """A sea route's way is computed over the sea: none of its legs crosses land, but a port's
    way in from its coast (a city a little inland, up its river's mouth: to its port, and from
    there to the nodes it sees) and a passage the land closes, joined (the Bosporus at 1:10m:
    ways.cbor's "joined")."""
    import shapely

    land = _land()
    (way,) = _ways(route)
    folder, _ = _atlas_folder()
    cities = {(c["x"] / 100, c["y"] / 100) for c in read_data(folder / "atlas.cbor")["cities"]}
    ways = read_data(folder / "ways.cbor")
    cities |= {(p[0] / 100, p[1] / 100) for p in ways["cities"] if p}
    joined = {
        frozenset((ways["p"][i][0] / 100, ways["p"][i][1] / 100) for i in pair) for pair in ways.get("joined", [])
    }
    # (a port's way in, a canal's from end to end: over land)
    seen = lambda p: (round((p[0] + 180) % 360 - 180, 2), p[1])  # noqa: E731  (across the 180th meridian)
    legs = [
        shapely.LineString((a, b))
        for a, b in itertools.pairwise(way)
        if seen(a) not in cities and seen(b) not in cities and frozenset((seen(a), seen(b))) not in joined
    ]
    assert len(legs) > 3
    # (a leg touching a coast at a point, shorter over it than the atlas's grid: not over land)
    assert not any(leg.within(land) or leg.intersection(land).length > 0.01 for leg in legs)
    assert check(way)


def test_an_island_in_the_open_sea_is_a_sea_routes_place():
    """Guam, Réunion, Madeira, the Azores: their nodes were those within a degree of them, and
    the open sea's are further: refused, "not by the sea". Every land no other touches (an
    island) has the nodes seen from off its coast; Magellan's route passes Guam."""
    import shapely

    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    ways = read_data(folder / "ways.cbor")["countries"]
    areas = {code: land(c["r"]) for code, c in countries.items()}
    # (an island: each piece of land it is on no larger than itself; Baikonur, within Kazakhstan's,
    # none)
    pieces = list(shapely.union_all(list(areas.values())).geoms)
    tree = shapely.STRtree(pieces)
    islands = [
        code
        for code, area in areas.items()
        if all(pieces[j].within(area.buffer(0.05)) for j in tree.query(area, predicate="intersects"))
    ]
    assert {"GUM", "REU", "PMD", "PAZ", "MUS", "CPV", "MDV"} <= set(islands)
    assert [code for code in islands if not ways[code]["s"]] == []
    (way,) = _ways('(legend: "Magellan", places: ("Séville", "Rio de Janeiro", "Guam", "Cebu"))')
    assert min(abs((x - 144.8 + 180) % 360 - 180) + abs(y - 13.4) for x, y in way) < 3  # (unwrapped)


def test_a_country_is_by_the_sea_when_its_own_land_has_a_coast():
    """A country is a sea route's place when its own outline reaches the sea, however short its
    coast (Monaco's, Bosnia's at Neum, Jordan's at Aqaba); one with no coast is not, however near
    the sea (Austria, within a degree of the Gulf of Trieste, was by the sea). A country whose
    only shore is the Caspian's is not either: the Caspian is a lake to the sea ways."""
    ways = read_data(atlas_folder() / "ways.cbor")["countries"]
    coasts = ("SVN", "BEL", "BIH", "IRQ", "COD", "JOR", "MCO", "HRV", "ITA", "RUS", "IRN")
    landlocked = (
        *("AUT", "CHE", "HUN", "SVK", "CZE", "SRB", "MKD", "LUX", "LIE", "BLR", "MDA"),
        *("MLI", "BOL", "PRY", "MNG", "LAO", "AFG", "ETH", "SMR", "VAT"),
        *("KAZ", "TKM", "AZE"),  # (the Caspian's shores alone)
    )
    assert [code for code in coasts if not ways[code]["s"]] == []
    assert [code for code in landlocked if ways[code]["s"] or "p" in ways[code]] == []


@pytest.mark.parametrize("country", ["Austria", "Switzerland", "Kazakhstan"])
def test_a_country_with_no_coast_is_no_sea_routes_place(country):
    """A sea route from a country with no coast refused, said, never drawn from the sea nearest
    it (Austria's from the Gulf of Trieste)."""
    route = f'#map(routes: ((legend: "A", places: ("{country}", "Egypt"), by: "sea"),))'
    with pytest.raises(Refused, match=f".{country}. is not by the sea"):
        compile_svg(route)


@pytest.mark.parametrize("country", ["Slovenia", "Monaco", "Bosnia and Herzegovina", "Jordan"])
def test_a_country_with_a_short_coast_is_a_sea_routes_place(country):
    """A country whose coast is a few kilometres long (Slovenia's, Monaco's, Bosnia's at Neum,
    Jordan's at Aqaba) is by the sea: a sea route goes from it."""
    route = f'#map(routes: ((legend: "A", places: ("{country}", "Egypt"), by: "sea"),))'
    assert compile_svg(route).startswith("<svg")


def test_a_land_route_goes_from_place_to_place():
    """A route by land: straight from each place to the next, in their order."""
    (way,) = _ways('(legend: "Soie", places: ("Xian", "Samarcande", "Bagdad"), by: "land")')
    assert len(way) == 3 and way[0][0] > way[1][0] > way[2][0]


def _colours(svg: str) -> set[str]:
    return set(re.findall(r'(?:fill|stroke)="(#[0-9a-f]{6})"', svg))


def test_routes_and_flows_drawn_in_their_colours_with_a_legend():
    """Each route and each kind of flow in its own colour, its arrows, and a legend under the
    map: with groups too, theirs beside."""
    plain = compile_svg('#map(cities: ("Lisbonne", "Calicut"), labels: false)')
    route = '(legend: "Vasco de Gama", places: ("Lisbonne", "Calicut"))'
    drawn = compile_svg(f"#map(routes: ({route},), labels: false)")
    assert len(_colours(drawn) - _colours(plain) - {"#000000"}) == 1  # its line and arrows (the legend's text black)
    height = lambda svg: float(re.search(r'height="([\d.]+)pt"', svg).group(1))  # noqa: E731
    flows = (
        '(from: "Mexique", to: "États-Unis", legend: "migrations"), (from: "Maroc", to: "France", legend: "tourisme")'
    )
    both = compile_svg(
        f'#map(routes: ({route},), flows: ({flows}), groups: ((legend: "G", countries: ("Inde",)),), labels: false)',
    )
    assert len(_colours(both) - _colours(drawn)) >= 3  # the two kinds of flows, the group's tint
    assert height(both) > height(plain)


def test_routes_and_flows_framed():
    """The frame holds every route's way and every flow's ends: the map of a voyage round
    Africa shows its south, a flow from Mexico to France both."""
    lone = compile_svg('#map(cities: ("Lisbonne", "Calicut"), labels: false)')
    round_africa = compile_svg('#map(routes: ((legend: "A", places: ("Lisbonne", "Calicut")),), labels: false)')

    def aspect(svg: str) -> float:
        size = re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', svg)
        return float(size.group(2)) / float(size.group(1))

    assert aspect(round_africa) > aspect(lone) * 1.3  # down to the Cape: taller
    flow = compile_svg('#map(flows: ((from: "Mexico", to: "Paris"),), labels: false)')
    dots = re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\(([\d.]+) ', flow)
    width = float(re.search(r'width="([\d.]+)pt"', flow).group(1))
    assert len(dots) == 2 and abs(float(dots[0]) - float(dots[1])) > width / 3


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ('routes: ((legend: "A", places: ("Lisbonne", "Atlantide")),)', r"no place called .Atlantide."),
        ('routes: ((legend: "A", places: ("Lisbonne",)),)', r"fewer than two places"),
        ('routes: ((legend: "A", places: ("Paris", "Calicut")),)', r".Paris. is not by the sea"),
        ('routes: ((legend: "A", places: ("Lisbonne", "mer Caspienne")),)', r"no way by sea"),
        ('routes: ((legend: "A", places: ("Lisbonne", "Calicut"), by: "air"),)', r"by .sea. or by .land."),
        ('routes: ((legend: "A", places: ("Lisbonne", "Calicut"), color: red),)', r"not .color."),
        ('routes: (("Lisbonne", "Calicut"),)', r"a route is \(legend"),
        ('flows: ((from: "Maroc"),)', r"a flow is \(from"),
        ('flows: ((from: "Maroc", to: "France", value: "beaucoup"),)', r"value is a number"),
        ('flows: ((from: ("Maroc", "Algérie"), to: "France"),)', r"several places .*from: \(places: \(…\), name: "),
        ("routes: (" + '(legend: "A", places: ("Lisbonne", "Calicut")),' * 9 + ")", r"at most 8 routes"),
    ],
)
def test_a_route_or_flow_wrongly_written_said(asked, said):
    """A route or flow the map can't draw stops the figure, saying why, for the AI to write
    it again; never guessed."""
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map({asked})")


def _point(name: str) -> tuple[float, float]:
    """A city's point in the atlas, in degrees (the first of that name)."""
    folder, _ = _atlas_folder()
    for c in read_data(folder / "atlas.cbor")["cities"]:
        if name in c["n"]:
            return c["x"] / 100, c["y"] / 100
    raise KeyError(name)


def test_a_city_whose_name_others_share_is_the_one_on_the_way():
    """A route's city whose name other cities bear is the one nearest the places before and
    after it, the most populated only when nothing says otherwise."""
    (east,) = _ways('(legend: "A", places: ("Beyrouth", "Tripoli"), by: "land")')
    (west,) = _ways('(legend: "A", places: ("Tunis", "Tripoli"), by: "land")')
    assert east[-1][0] > 30 > west[-1][0]


def test_a_place_said_with_its_country():
    """A place followed by its country after a comma is taken in that country; one the atlas
    lacks there is said, its country offered (never a namesake elsewhere, never guessed)."""
    (way,) = _ways('(legend: "A", places: ("Madrid", "Valencia, Venezuela"), by: "land")')
    assert way[-1][0] < -60  # Venezuela's, not Spain's
    # (one the atlas lacks there: said, the country offered, never El Salvador's capital)
    with pytest.raises(Refused, match=r"no place called .San Salvador. in Bahamas.*name the country"):
        compile_svg('#map(routes: ((legend: "A", places: ("Lisbonne", "San Salvador, Bahamas")),))')
    compile_svg('#map(cities: ("Valencia, Venezuela",))')


def test_an_ocean_is_all_its_parts():
    """An ocean the atlas holds in parts (north and south) is all of them: a route across the
    North Pacific stays in it, the ocean drawn whole."""
    (way,) = _ways('(legend: "A", places: ("Shanghai", "océan Pacifique", "Los Angeles"))')
    assert min(y for _, y in way) > 15
    one = compile_svg('#map(waters: ("North Pacific Ocean",))')
    whole = compile_svg('#map(waters: ("océan Pacifique",))')
    assert len(re.findall(r'fill="#b5d2ec"', whole)) > len(re.findall(r'fill="#b5d2ec"', one))


def test_a_flow_from_a_region_named_tinted_and_from_its_nearest_place():
    """A flow from several places (a region the atlas lacks) is named, its places tinted, its
    arrow leaving from the place nearest where it goes."""
    flow = '(from: (places: ("Mexique", "Brésil", "Colombie"), name: "Amérique latine"), to: "États-Unis")'
    ((start, end),) = _query("read-flows", (flow,), "(r.from.at, r.to.at)")
    folder, _ = _atlas_folder()
    ways = read_data(folder / "ways.cbor")
    assert start == ways["countries"]["MEX"]["at"] and end == ways["countries"]["USA"]["at"]
    # A region's name that is a city's too (Kuwait) is the country
    gulf = '(from: "Inde", to: (places: ("Arabie saoudite", "Koweït"), name: "Golfe"))'
    (kinds,) = _query("read-flows", (gulf,), "r.to.places.map(p => p.kind)")
    assert kinds == ["country", "country"]
    lone = compile_svg('#map(flows: ((from: "Mexique", to: "États-Unis"),), labels: false)')
    region = compile_svg(f"#map(flows: ({flow},), labels: false)")
    assert len(_fills(region)) > len(_fills(lone))  # the region's places


def _arrows(svg: str) -> list[tuple[float, float]]:
    """The flows' arrows: each its width and its line's length (start to end)."""
    found = re.findall(
        r'stroke-width="([\d.]+)" stroke-linecap="butt"[^>]*d="M 0 0m [-\d.]+ [-\d.]+c [-\d. ]*? ([-\d.]+) ([-\d.]+)"',
        svg,
    )
    return [(float(w), (float(dx) ** 2 + float(dy) ** 2) ** 0.5) for w, dx, dy in found]


def test_flows_long_enough_to_see_and_their_widths_apart():
    """On a world map an arrow between neighbours is still long enough to see, and the
    arrows' widths tell their values apart: the least the thinnest, the largest the widest."""
    svg = compile_svg(
        "#map(flows: ("
        '(from: "Allemagne", to: "Espagne", value: 2), (from: "Chine", to: "Thaïlande", value: 3),'
        '(from: "États-Unis", to: "Mexique", value: 2.5)), labels: false)',
    )
    arrows = _arrows(svg)
    assert len(arrows) == 3
    assert min(length for _, length in arrows) > 12
    widths = [w for w, _ in arrows]
    assert max(widths) >= 3 * min(widths)


def _labels(svg: str) -> list[tuple[float, float, float, float]]:
    """The names' boxes on the map: x, y, width, height."""
    found = re.findall(
        r'<g transform="translate\(([-\d.]+) ([-\d.]+)\)"><path fill="#ffffff00"[^>]*d="M 0 0v ([\d.]+)h ([\d.]+)v', svg
    )
    return [(float(x), float(y), float(w), float(h)) for x, y, h, w in found]


@pytest.mark.parametrize("part", ["Europe de l’Est", "Asie du Sud-Est", "Afrique de l'Ouest"])
def test_a_map_framed_on_a_part_of_the_world(part):
    """`frame` takes a part of the world, as its refusal said ("Europe de l'Est" was refused):
    its countries framed, a sprawling one (Russia) on its part near the others; `labels: (countries: true)`
    with no country asked names the countries within the frame where their name fits (a map
    framed alone named none)."""
    framed = compile_svg(f'#map(frame: "{part}", labels: (countries: true))')
    assert len(_labels(framed)) >= 2
    assert _labels(compile_svg(f'#map(frame: "{part}", labels: (countries: false))')) == []
    assert framed != compile_svg(
        f'#map(frame: "{"Afrique" if "Afrique" in part else "Asie" if "Asie" in part else "Europe"}",'
        " labels: (countries: true))"
    )


def test_names_never_cut_by_the_frame():
    """Every name stays whole within the map, the frame grown or the name moved in: a strait
    at the frame's edge too."""
    svg = compile_svg(
        '#map(cities: ("Shanghai", "Rotterdam"), routes: ((legend: "A", places: ("Shanghai", "Singapour",'
        ' "détroit de Malacca", "canal de Suez", "détroit de Gibraltar", "Rotterdam")),'
        ' (legend: "B", places: ("Shanghai", "océan Pacifique", "Los Angeles"))))',
    )
    width, height = (
        float(v) for v in re.search(r'fill="#e8f1f8"[^>]*d="M 0 0v ([\d.]+)h ([\d.]+)v', svg).groups()[::-1]
    )
    labels = _labels(svg)
    assert len(labels) >= 7
    for x, y, w, h in labels:
        assert x >= 0 and y >= 0 and x + w <= width + 0.01 and y + h <= height + 0.01


def test_a_sea_a_route_crosses_named_on_its_way():
    """A sea or an ocean a route crosses is named on itself, where the route crosses it
    (halfway from the place before to the place after), not where the route enters it."""
    svg = compile_svg('#map(routes: ((legend: "A", places: ("Séville", "océan Atlantique", "Rio de Janeiro")),))')
    (sea,) = [
        (float(x), float(y))
        for x, y in re.findall(
            r'<g transform="translate\(([-\d.]+) ([-\d.]+)\)"><path fill="#ffffff00"'
            r'[^<]*<g[^>]*><use[^>]*fill="#1f5a8f"',
            svg,
        )
    ]
    dots = sorted(
        float(y) for y in re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\([\d.]+ ([\d.]+)\)', svg)
    )
    assert dots[0] + 15 < sea[1] < dots[-1] - 15  # well south of Seville, north of Rio


def _atlas_value(tmp_path, expression: str):
    """What the atlas's map function computes, read back (a Typst value, as JSON)."""
    return internals(f"#metadata({expression}) <found>")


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


def _rings(svg: str) -> int:
    """How many small waters are ringed."""
    return len(re.findall(r'stroke="#1f5a8f"', svg))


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
    import atlas

    kept = json.loads(atlas.PASSAGES_FILE.read_text(encoding="utf-8"))
    assert [p["title"] for p in kept] == [title for title, _ in atlas.PASSAGES]
    assert all(p["n"] and len(p["xy"]) == 2 for p in kept)


def test_a_ring_round_the_pole_drawn_without_its_seam():
    """Natural Earth cuts a ring that goes round the world along the 180th meridian and the
    pole (Antarctica's): seen from above the pole, its outline drew a line from its coast to
    the pole. The outline leaves its seams out, the land stays whole."""
    from PIL import Image

    svg = compile_svg('#map(pole: "south", countries: ("Antarctique",), labels: false)')
    image = Image.open(io.BytesIO(to_png(svg))).convert("L")
    (w, h) = image.size
    # (the pole at the middle; the 180th meridian down from it, short of the Ross Sea's coast)
    assert all(image.getpixel((w // 2, h // 2 + dy)) > 200 for dy in range(3, h // 15))


def test_every_place_the_atlas_lacks_said_at_once():
    """A route through two places the atlas lacks was refused for the first only: the AI fixed
    it, met the second and gave up (the Arctic's sea routes, drawn by hand). Every one said in
    one message, the next try fixes them all."""
    body = (
        '#map(routes: ((legend: "R", places: ("Mourmansk", "mer de Nulle-Part", "mer des Tchouktches"), by: "sea"),'
        ' (legend: "P", places: ("Halifax", "baie de Nulle-Part"), by: "sea")))'
    )
    with pytest.raises(Refused, match='"mer de Nulle-Part", "baie de Nulle-Part"'):
        compile_svg(body)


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


def test_a_water_named_where_it_is_on_a_map_centred_on_a_pole():
    """A water's name goes at its own place, as drawn: on a map centred on the pole, the Arctic
    Ocean's was put where its longitude and latitude would be on a flat map, in a corner."""
    from PIL import Image, ImageChops

    def drawn(labels):
        body = f'#map(pole: "north", waters: ("océan Arctique",), labels: {labels})'
        svg = compile_svg(body)
        return Image.open(io.BytesIO(to_png(svg))).convert("RGB")

    # (where the name is: what it changes on the map)
    (x0, y0, x1, y1) = ImageChops.difference(drawn("true"), drawn("false")).getbbox()
    (w, h) = drawn("false").size
    assert w / 4 < (x0 + x1) / 2 < 3 * w / 4 and h / 4 < (y0 + y1) / 2 < 3 * h / 4


def test_a_region_that_is_a_country_shown_as_one():
    """« Danemark par le Groenland »: the AI put Greenland among Denmark's regions, but the
    atlas has it as a country of its own, and the map was refused (the Arctic drawn by hand)."""
    body = '#map(pole: "north", countries: ("Danemark", "États-Unis"), regions: ("Groenland", "Alaska"))'
    assert compile_svg(body).startswith("<svg")


def test_a_region_that_is_a_country_named_and_in_its_inset():
    """A region the atlas has as a country (Greenland among Denmark's regions, the Faroes):
    named like any region asked, and drawn in the inset it has when asked among the countries;
    an ordinary region (Brittany) named as ever, in no inset."""
    asked = '#map(countries: ("Danemark",), regions: ("Groenland",){})'
    assert compile_svg(asked.format(", labels: false")) == compile_svg(
        '#map(countries: ("Danemark", "Groenland"), labels: false)'
    )
    assert len(_labels(compile_svg(asked.format(", insets: false")))) == 1
    assert _labels(compile_svg(asked.format(", insets: false, labels: (regions: false)"))) == []
    assert len(_labels(compile_svg('#map(countries: ("Danemark",), regions: ("îles Féroé",), insets: false)'))) == 1
    ordinary = '#map(countries: ("France",), regions: ("Bretagne",){})'
    assert len(_labels(compile_svg(ordinary.format("")))) == 1
    assert compile_svg(ordinary.format("")) == compile_svg(ordinary.format(", insets: false"))


def test_a_name_the_atlas_lacks_answered_at_once():
    """The nearest names to one the atlas lacks were measured against every name of every
    water, each folded again: 9 seconds a figure, past the compile's limit under load (the
    tests on Windows cancelled). Measured on the keys folded already, those too long or too
    short skipped: the answer at once, the names as the atlas writes them. Timed against the
    same maps with names the atlas has, drawn just before on the machine as busy (every core
    at work, the packages unpacked first: a fixed limit failed then): no slower than them."""
    import time

    def timed(*maps: tuple[str, str | None]) -> float:
        start = time.monotonic()
        for body, refusal in maps:
            if refusal is None:
                compile_svg(body)
            else:
                with pytest.raises(Refused, match=refusal):
                    compile_svg(body)
        return time.monotonic() - start

    known = ('#map(waters: ("golfe de Gascogne",))', None), ('#map(rivers: ("Loire",))', None)
    timed(known[0])  # the packages unpacked (a new atlas: its archive), not timed
    drawn = timed(*known)
    refused = timed(
        ('#map(waters: ("golfe de Gascogn",))', 'it has "golfe de Gascogne"'),
        ('#map(rivers: ("Loir",))', 'it has "Loire"'),
    )
    assert refused < 3 * drawn + 1, (refused, drawn)


def _apart(labels: list[tuple[float, float, float, float]]) -> bool:
    return all(
        a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]
        for a, b in itertools.combinations(labels, 2)
    )


def test_a_routes_passages_ringed_their_names_apart():
    """The straits and the canal a route passes, too small to see on a world map: a ring at
    each, as waters' are, and every name apart (« détroit de Gibraltar » was written against
    « détroit de Malacca », east of the Mediterranean, with no mark for either)."""
    svg = compile_svg(
        '#map(cities: ("Shanghai", "Singapour", "Rotterdam", "Los Angeles"), routes: ((legend: "A", places:'
        ' ("Shanghai", "Singapour", "détroit de Malacca", "canal de Suez", "détroit de Gibraltar", "Rotterdam"),'
        ' by: "sea"), (legend: "B", places: ("Shanghai", "océan Pacifique", "Los Angeles"), by: "sea")))',
    )
    assert _rings(svg) >= 3
    labels = _labels(svg)
    assert len(labels) == 8
    assert _apart(labels)


def test_small_regions_named_beside_their_circles_apart():
    """Regions too small to see, close together (Guadeloupe and Martinique on a map of France
    and its overseas regions): each name beside its circle, none on another's (« Martinique »
    was written on « Guadeloupe »)."""
    svg = compile_svg(
        '#map(countries: ("France",), regions: ("Guadeloupe", "Martinique", "Guyane", "La Réunion", "Mayotte"))',
    )
    labels = _labels(svg)
    assert len(labels) == 5
    assert _apart(labels)


@pytest.mark.parametrize(
    ("part", "country"),
    [
        ("Guadeloupe", "France"),  # an overseas department: one of France's regions only
        ("Açores", "Portugal"),
        ("îles Canaries", "Espagne"),  # a group of provinces, by CLDR's name
        ("Hawaï", "États-Unis"),
        ("Svalbard", "Norvège"),
        ("Pays-Bas caribéens", "Pays-Bas"),  # Bonaire, Saba and Sint Eustatius: one ISO code
        ("Galápagos", "Équateur"),
    ],
)
def test_a_countrys_far_part_is_a_place_of_its_own(part, country):
    """Any country's far part (an overseas department, an archipelago across the sea) found
    by its name like a country, its map framed on it: "Guadeloupe" was refused as a country,
    then as a relief, and the drawing fell back to SVG."""
    alone = compile_svg(f'#map(countries: ("{part}",), labels: false)')
    assert alone != compile_svg(f'#map(countries: ("{country}",), labels: false)')


def _height(svg: str) -> float:
    return float(re.search(r'height="([\d.]+)pt"', svg).group(1))


def test_a_country_with_its_far_parts_draws_them_in_insets():
    """A country with its far parts or lands (Denmark, Greenland and the Faroes; the United
    States with Hawaii): the country's map, each far one in an inset under it, named; not a
    world map where the country is a speck. `insets: false`: where they lie, one map."""
    for asked in ('"Danemark", "Groenland", "îles Féroé"', '"États-Unis", "Hawaï", "Porto Rico"'):
        insets = compile_svg(f"#map(countries: ({asked}), labels: false)")
        one = compile_svg(f"#map(countries: ({asked}), labels: false, insets: false)")
        assert _height(insets) > _height(one) * 1.2, asked
    # (a land near its country, Jersey by the United Kingdom: no inset)
    near = compile_svg('#map(countries: ("Royaume-Uni", "Jersey"), labels: false)')
    assert near == compile_svg('#map(countries: ("Royaume-Uni", "Jersey"), labels: false, insets: false)')


def test_a_far_part_a_city_is_in_drawn_in_its_inset():
    """France with Cayenne and Fort-de-France: the map stretched across the Atlantic to them,
    France a speck. A city asked in a far part of a country shown: that part in an inset, the
    city in it; a city on the country's own land: no inset."""
    insets = compile_svg('#map(countries: ("France",), cities: ("Paris", "Cayenne", "Fort-de-France"), labels: false)')
    one = compile_svg(
        '#map(countries: ("France",), cities: ("Paris", "Cayenne", "Fort-de-France"), labels: false, insets: false)'
    )
    assert _height(insets) > _height(one) * 1.2
    near = compile_svg('#map(countries: ("France",), cities: ("Paris", "Lyon"), labels: false)')
    assert near == compile_svg('#map(countries: ("France",), cities: ("Paris", "Lyon"), labels: false, insets: false)')


_US = '#map(countries: "United States", cities: ("Washington", "New York", "Los Angeles"{}){})'


def test_a_countrys_far_parts_like_its_main_land_drawn_in_insets_always():
    """The United States alone: the contiguous states, Alaska and Hawaii each in an inset under
    them, named, as a school atlas draws them, their cities asked or not (Alaska and Hawaii were
    not drawn at all). A country's overseas départements (France's) only when asked; a part its
    country's frame nearly reaches (Kaliningrad beside Russia) on its map, in no inset."""
    alone = compile_svg(_US.format("", ""))
    assert alone == compile_svg(_US.format("", "").replace('"United States"', '("United States", "Alaska", "Hawaii")'))
    assert _height(alone) > _height(compile_svg(_US.format("", ", insets: false"))) * 1.2
    russia = '#map(countries: ("Russia", "Kaliningrad"), cities: ("Moscow", "Kaliningrad"), labels: false{})'
    assert compile_svg(russia.format("")) == compile_svg(russia.format(", insets: false"))


def test_an_inset_at_a_sensible_size():
    """An inset is half the map's width at most and half its main map's height: Hawaii's, alone
    under the United States, was as large as the map, taller than the states' map."""
    main = _height(compile_svg(_US.format("", ", insets: false")))
    honolulu = _height(compile_svg('#map(countries: "United States", cities: ("Washington", "Honolulu"))'))
    assert honolulu - main < main * 0.75, (honolulu, main)


def test_a_city_of_a_far_state_in_its_inset_the_map_not_stretched():
    """Anchorage asked with the United States: in Alaska's inset, the states' map as without it
    (it was stretched up and west to Alaska, most of it the sea and Canada); Honolulu in
    Hawaii's."""
    without = compile_svg(_US.format("", ""))
    both = compile_svg(_US.format(', "Anchorage", "Honolulu"', ""))
    assert _height(both) == _height(without)
    assert len(_labels(both)) == len(_labels(without)) + 2


def test_a_river_of_a_far_state_in_its_inset_the_others_on_the_map():
    """The United States with the Mississippi and the Yukon: the Yukon in Alaska's inset, the
    Mississippi on the states' map, the map as with the Mississippi alone; the insets were each
    given every river and framed on them, Alaska and Hawaii specks beside the Mississippi."""
    river = '#map(countries: "United States", rivers: ({}))'
    alone, both = compile_svg(river.format('"Mississippi",')), compile_svg(river.format('"Mississippi", "Yukon"'))
    assert _height(both) == _height(alone)
    assert len(_labels(both)) == len(_labels(alone)) + 1 == 2


def test_a_countrys_copies_of_its_far_parts_found():
    """Natural Earth's countries hold some far parts the atlas has as places of their own,
    coarser (France's five overseas départements, Portugal's Azores and Madeira, Hawaii,
    Kaliningrad…): each such copy found (within its part's box), the country's other land kept."""
    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    parts: dict = {}
    for code, c in countries.items():
        if "t" in c and "o" in c:
            parts.setdefault(c["o"], []).append(code)
    left = {}
    for owner, codes in parts.items():
        boxes = [countries[c]["b"] for c in codes]
        typst_boxes = "(" + "".join(f"({x0}, {y0}, {x1}, {y1})," for x0, y0, x1, y1 in boxes) + ")"
        rings = f'cbor("preview/notosaurus-atlas/{VERSION}/atlas.cbor").countries.at("{owner}").r.map(unring)'
        kept = internals(f"#metadata(without-copies({rings}, {typst_boxes}).len()) <found>")
        left[owner] = (len(countries[owner]["r"]) - kept, kept)
    copied = {o for o, (gone, _) in left.items() if gone}
    assert {"FRA", "PRT", "ESP", "USA", "RUS", "NOR", "ECU", "MUS", "SLB"} <= copied, left
    assert left["FRA"][0] == 6 and all(kept > 0 for _, kept in left.values()), left


@pytest.mark.parametrize("part", ["La Réunion", "Mayotte", "Martinique"])
def test_a_far_part_shown_without_its_countrys_outline_under_it(part):
    """La Réunion drawn white on its own outline, and grey under it France's own outline of it
    (another source's), showing at its edges in an inset. Its country's outline of it left
    out: no grey within the island's bounds."""
    from PIL import Image

    png = Image.open(io.BytesIO(to_png(compile_svg(f'#map(countries: ("{part}",), labels: false)')))).convert("RGB")
    w, h = png.size
    inner = png.crop((w // 10, h // 10, w - w // 10, h - h // 10))
    pixels = inner.load()
    white = [(x, y) for x in range(inner.width) for y in range(inner.height) if pixels[x, y] == (255, 255, 255)]
    x0, x1 = min(x for x, _ in white), max(x for x, _ in white)
    y0, y1 = min(y for _, y in white), max(y for _, y in white)
    grey = sum(1 for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if all(abs(c - 228) <= 3 for c in pixels[x, y]))
    assert grey == 0, (part, grey)


def test_a_part_of_the_world_is_its_countries():
    """A part of the world a lesson names (East Asia, Latin America, the Maghreb) is its
    countries: in a group, coloured; a flow's end, tinted and named ("Asie de l'Est" was
    refused as a place)."""
    group = lambda countries: compile_svg(  # noqa: E731
        f'#map(groups: ((legend: "A", countries: {countries}),), labels: false)'
    )
    assert group('("Maghreb",)') == group('("Maroc", "Algérie", "Tunisie")')
    assert group('("Asie de l\'Est",)') != group('("Chine",)')
    (places,) = _query("read-flows", ('(from: "Asie de l\'Est", to: "Amérique latine")',), "r.to.places.len()")
    assert places > 20


@pytest.mark.parametrize(
    ("country", "names"),
    [
        ("Italie", ("Lombardie", "Lombardia", "Lombardy")),  # a group of provinces
        ("Italie", ("Pouilles", "Puglia", "Apulia")),
        ("Espagne", ("Andalousie", "Andalucía", "Andalusia")),
        ("Allemagne", ("Bavière", "Bayern", "Bavaria")),
    ],
)
def test_a_region_by_its_name_in_every_language(country, names):
    """Any country's regions by their names in the page's languages and their own ("Lombardie",
    "Puglia" were refused: Natural Earth names Italy's regions once, in Italian or English)."""
    maps = {compile_svg(f'#map(countries: ("{country}",), regions: ("{n}",), labels: false)') for n in names}
    assert len(maps) == 1


@pytest.mark.parametrize("land", ["Gibraltar", "Sint Maarten", "Monaco", "Vatican", "Tuvalu"])
def test_a_land_too_small_for_the_countries_scale_is_a_country(land):
    """Gibraltar, Sint Maarten, Monaco: lands Natural Earth's countries leave out, found as
    countries ("Gibraltar" was refused, and the British territories' map fell back to SVG)."""
    assert compile_svg(f'#map(countries: ("{land}",), labels: false)').startswith("<svg")


def _bubbles(svg: str) -> list[float]:
    """The radii of the proportional circles, in their drawing's order (the map's, largest
    first, then the legend's)."""
    return [float(r) for r in re.findall(r'stroke="#b52020"[^>]*d="M 0 0m 0 ([\d.]+)c', svg)]


def test_cities_sized_by_their_values():
    """Proportional circles: a city's circle's area its value (four times the value, twice the
    radius), the legend the largest's and a round one under it; population(), the atlas's
    own (Tokyo's larger than Paris's)."""
    svg = compile_svg(
        '#map(cities: ("Paris", "Lyon"), circles: (values: ("Paris": 36, "Lyon": 9), unit: "millions"), labels: false)'
    )
    big, small, *legend = _bubbles(svg)
    assert big == pytest.approx(2 * small, rel=0.02)
    assert len(legend) == 2 and legend[0] == pytest.approx(big, rel=0.02)
    plain = compile_svg('#map(cities: ("Paris", "Lyon"), labels: false)')
    height = lambda svg: float(re.search(r'height="([\d.]+)pt"', svg).group(1))  # noqa: E731
    assert height(svg) > height(plain) and _bubbles(plain) == []
    tokyo, paris, *_ = _bubbles(
        compile_svg('#map(circles: (values: population("Tokyo", "Paris"), unit: "millions"), labels: false)')
    )
    assert tokyo > 1.5 * paris
    with pytest.raises(Refused, match=r"circles is \(values: .*unit"):
        compile_svg('#map(cities: ("Paris",), circles: (values: ("Paris": 2)))')
    with pytest.raises(Refused, match=r"circles is \(values:"):
        compile_svg('#map(cities: ("Paris",), circles: ("Paris": 2))')


def test_the_atlas_populations_asked_by_name():
    """population(): each city's urban area in millions, as `cities` names it (in any of the
    page's languages, "Name, Country" for one of several); the map's `circles` never takes them
    of itself: "population" refused, population() offered."""
    tokyo = compile_svg('#repr(population("Tokyo", "Séville").values())')
    assert compile_svg('#repr(population("TOKYO", "Seville").values())') == tokyo
    with pytest.raises(Refused, match=r'or population\("Tokyo", "Delhi"\)'):
        compile_svg('#map(cities: ("Tokyo",), circles: (values: "population", unit: "millions"))')
    with pytest.raises(Refused, match=r'no city called "Atlantis"'):
        compile_svg('#population("Atlantis")')


@pytest.mark.parametrize(
    ("name", "home", "code", "two"), [("Hyderabad", "Pakistan", "PAK", "PK"), ("Valencia", "Spain", "ESP", "ES")]
)
def test_population_and_the_map_take_the_same_city(name, home, code, two):
    """A name cities of several countries share: population() knew no map's countries and
    took the most populated (India's Hyderabad, 6.4 million), the map then drawing its own
    country's (Pakistan's) with India's number. population() refuses it, saying "Name, CC";
    so written, the map draws the very city whose number it is."""
    with pytest.raises(Refused, match=rf'several cities called "{name}".*"{name}, {two}"'):
        compile_svg(f'#population("{name}")')
    atlas = read_data(atlas_folder() / "atlas.cbor")
    city = next(c for c in atlas["cities"] if name.lower() in c["k"] and c["c"] == code)
    value = max(0.1, round(city["p"] / 1_000_000, 1))
    qualified = f"{name}, {two}"
    drawn = f'#map(countries: ("{home}",), circles: (values: population("{qualified}"), unit: "millions"))'
    assert compile_svg(drawn) == compile_svg(
        f'#map(countries: ("{home}",), circles: (values: ("{qualified}": {value}), unit: "millions"))'
    )


def _dashed_length(svg: str) -> float:
    """How long the dashed lines are (a zone's outline), along their segments."""
    total = 0.0
    for d in re.findall(r'stroke-dasharray="[^"]*" d="([^"]+)"', svg):
        for dx, dy in re.findall(r"l ([-\d.]+) ([-\d.]+)", d):
            total += (float(dx) ** 2 + float(dy) ** 2) ** 0.5
    return total


def test_a_zone_is_one_area_outlined_with_its_name_in_the_legend():
    """A zone of regions (two départements side by side): tinted, its outline dashed without
    the border they share (one area: shorter than their two outlines); one spanning cities (a
    megalopolis) rounded around them; each named in the legend."""
    zone = lambda regions: compile_svg(  # noqa: E731
        f'#map(countries: ("France",), zones: ((legend: "Z", regions: ({regions})),), labels: false)'
    )
    both, meuse, marne = zone('"Meuse", "Haute-Marne"'), zone('"Meuse",'), zone('"Haute-Marne",')
    assert 0 < _dashed_length(both) < 0.95 * (_dashed_length(meuse) + _dashed_length(marne))
    plain = compile_svg('#map(countries: ("États-Unis",), labels: false, insets: false)')
    megalopolis = compile_svg(
        '#map(countries: ("États-Unis",), zones: ((legend: "Mégalopolis", places: ("Boston", "New York",'
        ' "Washington")),), labels: false)',
    )
    height = lambda svg: float(re.search(r'height="([\d.]+)pt"', svg).group(1))  # noqa: E731
    assert _dashed_length(megalopolis) > 0 and height(megalopolis) > height(plain)


@pytest.mark.parametrize(
    ("zones", "said"),
    [
        ('((regions: ("Meuse",)),)', r"a zone is \(legend"),
        ('((legend: "Z"),)', r"covers nothing"),
        ('((legend: "Z", regions: ("Meuse",), colour: red),)', r"colour is one of the map's 8, .orange., .blue."),
        ('((legend: "Z", regions: ("Meuse",), colour: "purple"),)', r"not .purple."),
        ('((legend: "Z", regions: ("Atlantis",)),)', r"no region called .Atlantis."),
    ],
)
def test_a_zone_wrongly_written_said(zones, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: ("France",), zones: {zones})')


def test_countries_named_on_their_land_or_beside_it():
    """A map of several countries (Southern Africa's) names each: on its land where its name
    fits (Angola, Namibia), beside it with a line where it doesn't (Zimbabwe); `labels: (countries: false)`
    none; a single country is not named."""
    body = '#map(countries: ("Afrique du Sud", "Namibie", "Botswana", "Angola", "Zimbabwe", "Mozambique"){})'
    named, bare = (compile_svg(body.format(extra)) for extra in ("", ", labels: (countries: false)"))
    assert len(_labels(named)) == 6 and _labels(bare) == []
    assert re.search(r'<path[^>]*stroke="#5a5a5a"', named)  # a line to a name beside its country
    assert _labels(compile_svg('#map(countries: ("France",))')) == []


def test_every_country_shown_named_even_crowded():
    """West Africa's small countries side by side: each named, on its land or beside it with a
    line where no place is clear (Zimbabwe, Botswana once left out), never dropped."""
    names = (
        "Sénégal",
        "Gambie",
        "Guinée-Bissau",
        "Guinée",
        "Sierra Leone",
        "Liberia",
        "Côte d'Ivoire",
        "Ghana",
        "Togo",
        "Bénin",
        "Burkina Faso",
        "Mali",
    )
    countries = ", ".join(f'"{n}"' for n in names)
    svg = compile_svg(f'#map(countries: ({countries}), cities: ("Dakar", "Accra"))')
    assert len(_labels(svg)) == len(names) + 2


def test_a_circles_legend_writes_its_unit():
    """The circles' legend: each of its two numbers with its unit ("37,4 millions"), not
    numbers alone: a unit four letters longer, eight glyphs more."""
    glyphs = lambda unit: len(  # noqa: E731
        re.findall(
            r"<use",
            compile_svg(f'#map(cities: ("Paris",), circles: (values: ("Paris": 2), unit: "{unit}"), labels: false)'),
        )
    )
    assert glyphs("QQQQQ") - glyphs("Q") == 8


def test_a_part_of_the_world_shown_names_each_of_its_countries():
    """A part of the world in countries (the Maghreb) with another country: each of its
    countries named by its own name, as when listed one by one (the names were paired with
    the countries in order, "Maghreb" written on Morocco and "France" on Algeria)."""
    svg = lambda countries: compile_svg(f"#map(countries: ({countries}), labels: (countries: true))")  # noqa: E731
    assert svg('"Maghreb", "France"') == svg('"Maroc", "Algérie", "Tunisie", "France"')


def test_circles_zones_and_a_frame_on_a_country_with_far_parts():
    """A country with its far parts (France and Guadeloupe) and circles, a zone or a frame:
    one map with them (the map with insets took none of them: "unexpected argument")."""
    for extra in (
        'cities: ("Paris",), circles: (values: ("Paris": 2), unit: "millions")',
        'zones: ((legend: "Z", regions: ("Bretagne",)),)',
        'frame: "France"',
    ):
        svg = compile_svg(f'#map(countries: ("France", "Guadeloupe"), {extra})')
        assert svg.startswith("<svg"), extra


@pytest.mark.parametrize("land", ["La Réunion", "Bermudes", "Sainte-Hélène", "îles Caïmans", "Guadeloupe"])
def test_a_small_land_has_its_real_outline(land):
    """An inset magnifies a small land: its outline from Natural Earth's 1:10m regions, by its
    own size (La Réunion was a heptagon, Bermuda and Saint Helena triangles: the countries'
    1:50m outline simplified at their scale)."""
    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    code = next(code for code, c in countries.items() if land.lower() in (n.lower() for n in c["n"]))
    assert max(len(r) for r in countries[code]["r"]) >= 14, countries[code]["r"]


def test_a_countrys_nations_are_its_regions():
    """The United Kingdom's nations are its regions, by their names in any language (« Écosse »
    was refused as a region, then "Scotland" as a country: the map fell back to a drawing);
    asked as a country, the refusal says whose region it is."""
    for name in ("Écosse", "Scotland", "pays de Galles", "Irlande du Nord", "Angleterre"):
        svg = compile_svg(f'#map(countries: ("Royaume-Uni",), regions: ("{name}",))')
        assert svg.startswith("<svg"), name
    # and their capitals are cities (Belfast was refused as one: a district's name)
    body = '#map(countries: ("Royaume-Uni",), cities: ("Édimbourg", "Cardiff", "Belfast"))'
    assert compile_svg(body).startswith("<svg")
    with pytest.raises(Refused, match="is a region of"):
        compile_svg('#map(countries: ("Scotland",))')


@pytest.mark.parametrize("part", ["Afrique de l'Ouest", "Antilles", "Afrique de l'Est"])
def test_a_part_of_the_world_by_its_usual_name_is_a_flows_end(part):
    """A part of the world by the name lessons give it (« Afrique de l'Ouest », not CLDR's
    « Afrique occidentale »; « Antilles », the Caribbean) is a flow's end: the triangular trade
    lost a drawing to both."""
    body = f'#map(flows: ((from: "Europe de l\'Ouest", to: "{part}"),))'
    assert compile_svg(body).startswith("<svg")


@pytest.mark.parametrize("place", ["Éphèse", "Dunhuang", "Bethléem"])
def test_more_places_of_history_lessons(place):
    """Places the syllabus names that the atlas lacked (Éphèse for Christianity's spread,
    Dunhuang on the Silk Road): the map refused them, then fell back to a drawing."""
    assert compile_svg(f'#map(cities: ("{place}",))').startswith("<svg")


def _city_degrees(name: str) -> tuple[float, float]:
    """A city of the atlas, (latitude, longitude) in degrees, as the atlas keeps it."""
    folder, _ = _atlas_folder()
    atlas = read_data(folder / "atlas.cbor")
    city = next(c for c in atlas["cities"] if name in c["n"])
    return city["y"] / atlas["scale"], city["x"] / atlas["scale"]


def test_a_point_by_its_coordinates_is_placed_as_the_atlas_places_its_cities():
    """A place the atlas lacks, given by its latitude and longitude: drawn where a city of the
    atlas at those coordinates is (the same map, Paris given by its coordinates or by its
    name)."""
    lat, lon = _city_degrees("Paris")
    by_name = compile_svg('#map(countries: ("France",), cities: ("Paris",), labels: false)')
    by_point = compile_svg(f'#map(countries: ("France",), points: ((name: "P", at: ({lat}, {lon})),), labels: false)')
    assert by_point == by_name


def test_a_line_through_its_points_in_its_style_with_its_legend():
    """A line the atlas has no way for (a wall, a road, a front): drawn through its points in
    its style's colour, its name in the legend."""
    wall = (
        '#map(countries: ("Chine",), labels: false, lines: ((name: "QQQQQ", through: ((40.4, 116.6),'
        ' (39.9, 111.0), (39.8, 98.2)), style: "wall"),))'
    )
    svg = compile_svg(wall)
    plain = compile_svg('#map(countries: ("Chine",), labels: false)')
    assert "#5b3a1e" in svg and "#5b3a1e" not in plain
    assert len(re.findall(r"<use", svg)) >= len(re.findall(r"<use", plain)) + 5  # its name in the legend


def test_a_zone_by_its_outline():
    """A zone no region nor city makes, given by its outline (three points or more): tinted,
    its outline dashed, as the other zones."""
    svg = compile_svg(
        '#map(countries: ("France",), labels: false, zones: ((legend: "Z", around: ((48.6, 1.3), (48.5, 2.2),'
        " (48.0, 2.1), (47.9, 1.2))),))",
    )
    assert _dashed_length(svg) > 0


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ('points: ((name: "P", at: (95, 2)),)', r"a latitude is between -90 and 90"),
        ('points: ((name: "P", at: "Paris"),)', r"named as the atlas names it"),
        ('lines: ((name: "L", through: ((48, 2),), style: "wall"),)', r"two points"),
        ('lines: ((name: "L", through: ((48, 2), (47, 3)), style: "zigzag"),)', r"a line's style is"),
        ('zones: ((legend: "Z", around: ((48, 2), (47, 3))),)', r"three points"),
        ('cities: ("Atlantis",)', r"no city called .Atlantis."),
    ],
)
def test_coordinates_wrongly_written_said(asked, said):
    """What the map can't draw by coordinates stops the figure, saying why; a place the atlas
    lacks asked by its name is still refused as before (its coordinates are only for it)."""
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: ("France",), {asked})')


def _atlas_tools():
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas

    return atlas


def test_coarse_outlines_keep_neighbours_joined_and_leave_specks_out():
    """A wide frame's outlines (tools/atlas.py, coarsen): fewer points; a border two countries
    share simplified once (the same points in both); a speck of an island left out, never a
    country's largest part."""
    atlas = _atlas_tools()
    scale = atlas.SCALE
    # two countries side by side, their border a zigzag of 1/100° steps; one with a speck
    zig = [[0, y * 10 + (y % 2) * 3] for y in range(101)]
    west = [[-2000, 0], *zig, [-2000, 1000]]
    east = [*zig, [2000, 1000], [2000, 0]]
    speck = [[3000, 3000], [3010, 3000], [3010, 3010]]
    tiny = [[5000, 5000], [5004, 5000], [5004, 5004]]
    countries = {"W": {"r": [west]}, "E": {"r": [east, speck]}, "T": {"r": [tiny]}}
    coarse = atlas.coarsen(countries)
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


def test_a_copy_round_the_world_left_out_when_it_misses_the_frame():
    """On a map crossed by routes each ring may be drawn moved by ±360°: only the copies that
    meet the frame are worked out (a world map's rings once, not three times)."""
    full = 36000
    (middle, east_edge, east_frame) = internals(
        "#metadata((\n"
        f"  copies((-1000, 0, 1000, 500), (0, {full}, -{full}), (-18900, -9000, 18900, 9000)),\n"
        f"  copies((17000, 0, 18000, 500), (0, {full}, -{full}), (-18900, -9000, 18900, 9000)),\n"
        f"  copies((17000, 0, 18000, 500), (0, {full}, -{full}), (10000, -9000, 20000, 9000)),\n"
        ")) <found>"
    )
    assert middle == [0], middle
    assert sorted(east_edge) == [-full, 0], east_edge  # its copy moved west meets the frame's west edge
    assert east_frame == [0], east_frame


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


def test_places_by_their_codes():
    """The safe way to name a place: a country by its ISO 3166-1 code (alpha-3 or alpha-2), a
    region by its ISO 3166-2 code, a city by its country's code after a comma or by its
    Wikidata item: the same map as by their names."""
    same = lambda *bodies: len({compile_svg(b) for b in bodies}) == 1  # noqa: E731
    assert same(*(f'#map(countries: ("{c}",), labels: false)' for c in ("France", "FRA", "FR", "fr")))
    assert same(*(f'#map(countries: ("France",), regions: ("{r}",), labels: false)' for r in ("Bretagne", "FR-BRE")))
    assert same(*(f'#map(countries: ("États-Unis",), regions: ("{r}",), labels: false)' for r in ("Texas", "US-TX")))
    assert same(*(f'#map(cities: ("{c}",), labels: false)' for c in ("Paris", "Q90", "Paris, FR", "Paris, FRA")))
    brest = {compile_svg(f'#map(cities: ("{c}",), labels: false)') for c in ("Brest, FR", "Brest, BY")}
    assert len(brest) == 2


def test_a_homonym_afar_is_refused_not_taken():
    """ "Brest" on a map of France gave Belarus's Brest, unsaid. A city of the name in none of
    the map's countries and away from them is refused, saying how to write the one afar; given
    with its country, or on a map of no country, it is drawn; a neighbour's stays (London
    beside France)."""
    assert compile_svg('#map(countries: ("France",), cities: ("Brest",), labels: false)') == compile_svg(
        '#map(countries: ("France",), cities: ("Brest, FR",), labels: false)'
    )
    with pytest.raises(
        Refused, match=r'no city called "Minsk" in the map.s countries \(FRA\).*"Minsk, BY" if that one'
    ):
        compile_svg('#map(countries: ("France",), cities: ("Minsk",))')
    assert compile_svg('#map(countries: ("France",), cities: ("Minsk, BY",))').startswith("<svg")
    assert compile_svg('#map(countries: ("France",), cities: ("London",))').startswith("<svg")
    assert compile_svg('#map(cities: ("Minsk",))').startswith("<svg")


def test_a_far_land_asked_as_a_region_is_drawn():
    """Greenland among Denmark's regions framed the map westward, on the sea, Greenland itself
    left out (the frame's crop for a land far larger than the others, meant for Russia beside
    Europe, cut it to its part nearest Denmark: sea). On one map (`insets: false`), a land away
    from the others is framed whole: the map as wide as Greenland and Denmark."""

    def aspect(svg):
        w, h = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
        return w, h

    both = compile_svg('#map(countries: ("Danemark",), regions: ("Groenland",), insets: false, labels: false)')
    width, height = aspect(both)
    assert height > 0.8 * width  # (Greenland's 30 degrees of latitude, not a band of sea)
    assert both == compile_svg('#map(countries: ("Danemark", "Groenland"), insets: false, labels: false)')


def test_names_written_in_the_documents_language():
    """`lang: auto` (the document's language, text.lang): a place named in another of the six
    languages, or by a code, is written in the document's ("Munich" in a German document:
    München); one in its language already, or a former name the atlas knows (Königsberg),
    as written; `lang: none` as written; a language outside the six as written."""
    city = lambda lang, name, extra="": compile_svg(  # noqa: E731
        f'#set text(lang: "{lang}")\n#map(cities: ("{name}",){extra})'
    )
    assert city("de", "Munich") == city("de", "München") == city("de", "Q1726") == city("fr", "München", ', lang: "de"')
    assert city("fr", "München") == city("fr", "Munich") != city("de", "Munich")
    assert city("de", "Munich", ", lang: none") != city("de", "München", ", lang: none")
    assert city("de", "Königsberg") != city("de", "Kaliningrad")
    assert city("nl", "Munich") != city("nl", "München")
    country = lambda lang, name: compile_svg(f'#set text(lang: "{lang}")\n#map(countries: ("{name}", "Pologne"))')  # noqa: E731
    assert country("en", "Allemagne") == country("en", "Germany") == country("en", "DEU")
    river = lambda lang, name: compile_svg(f'#set text(lang: "{lang}")\n#map(rivers: ("{name}",))')  # noqa: E731
    assert river("de", "Rhin") == river("de", "Rhein") != river("fr", "Rhein")


def test_the_maps_own_icons():
    """`icon-set: auto` (the default): each of the map's icons (Maki's) drawn by any word naming it;
    an unknown word refused, saying the words there are (not a silent dot); a function of the
    document's still draws them."""
    words = read_data(atlas_folder() / "icons.json")["words"]
    icons = ", ".join(f'(at: "Paris", icon: "{w}")' for w in sorted(words))
    assert compile_svg(f'#map(countries: ("France",), points: ({icons},))').startswith("<svg")
    harbor = compile_svg('#map(countries: ("France",), points: ((at: "Marseille", icon: "harbor", legend: "Port"),))')
    assert harbor == compile_svg(
        '#map(countries: ("France",), points: ((at: "Marseille", icon: "Port", legend: "Port"),))'
    )
    with pytest.raises(Refused, match=r'no icon called "spaceport" among the map.s \d+ .*"harbor"'):
        compile_svg('#map(countries: ("France",), points: ((at: "Marseille", icon: "spaceport"),))')
    own = "#let mine(word, size: 10pt) = box(width: size, height: size, fill: navy)\n"
    drawn = compile_svg(
        own + '#map(countries: ("France",), icon-set: mine, points: ((at: "Marseille", icon: "spaceport"),))'
    )
    assert drawn != harbor and drawn.startswith("<svg")


def test_a_frame_on_a_region_of_the_maps_countries_before_a_country_elsewhere():
    """A map of the United States framed on "Georgia" was framed on the country of the
    Caucasus (the world, from Atlanta to Tbilisi): a region of the map's own countries comes
    first, as its code would say."""
    body = (
        '#map(countries: ("United States",), regions: ("Georgia", "Florida"), frame: ("{}", "Florida"), labels: false)'
    )
    assert compile_svg(body.format("Georgia")) == compile_svg(body.format("US-GA"))
    assert compile_svg('#map(countries: ("Armenia",), frame: "Georgia", labels: false)').startswith("<svg")


def _width(svg: str) -> float:
    return float(re.search(r'width="([\d.]+)pt"', svg).group(1))


def test_coordinates_across_the_180th_meridian_framed_the_short_way():
    """A line, a zone's outline or points on either side of the 180th meridian (Fiji's): the
    Pacific around them, the line and the outline across it in one piece; they were framed
    from 179° west to 179° east, the whole world, the line drawn across it."""
    line = compile_svg('#map(lines: ((name: "L", through: ((-17, 178), (-17, -178))),))')
    zone = compile_svg(
        '#map(countries: ("Fiji",), zones: ((legend: "Z", around: ((-15, 175), (-15, -175), (-20, -175),'
        " (-20, 175))),))"
    )
    points = compile_svg('#map(points: ((name: "A", at: (-17, 179)), (name: "B", at: (-17, -179))))')
    for svg in (line, zone, points):
        assert svg.count('fill="#e4e4e4"') < 20  # (the world's countries in grey: not drawn)
    a, b = (float(x) for x in re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\(([\d.]+) ', points))
    assert abs(a - b) < 0.6 * _width(points)
    assert _dashed_length(zone) < 4 * _width(zone)  # (its outline once round, never across the page)


def test_every_name_placed_in_its_places_frame():
    """Every sea's, relief's, lake's and region's name places within its frame: across the 180th
    meridian (the Bering Sea, the Aleutians, the Ross Sea), on its larger part's side as its
    outline is. Its larger part west of the meridian, its smaller part's place was left 360°
    away, the name put on the other edge of the world."""
    folder = atlas_folder()
    found = [*read_data(folder / "waters.cbor"), *read_data(folder / "reliefs.cbor")]
    world = read_data(folder / "atlas.cbor")
    found += [*world["lakes"], *world["areas"]]
    for path in sorted((folder / "regions").glob("*.cbor")):
        regions = read_data(path)
        found += [*regions["units"], *regions["groups"]]
    astray = [
        (place["n"][0], place["b"], at)
        for place in found
        if place.get("b") and place.get("at")
        for at in place["at"]
        if not place["b"][0] <= at[0] <= place["b"][2]
    ]
    assert not astray, astray[:10]


def test_every_shape_across_the_180th_meridian_in_one_piece():
    """Every sea, relief and region Natural Earth cuts along the 180th meridian (the Bering
    Sea, the Aleutians, Chukotka) is one shape on one side of it: no two of its rings meet
    along the meridian (a side of one on it beside a side of another), unless it goes round the
    whole world (the Arctic Ocean). Its halves were simplified apart, as coarsely as if each
    were as wide as the world, drawn as a wedge with a seam between them."""
    folder = atlas_folder()
    found = [*read_data(folder / "waters.cbor"), *read_data(folder / "reliefs.cbor")]
    for path in sorted((folder / "regions").glob("*.cbor")):
        regions = read_data(path)
        found += [*regions["units"], *regions["groups"]]

    def on_meridian(ring: list) -> list:  # (its sides along the meridian: their latitudes)
        sides = zip(ring, ring[1:] + ring[:1], strict=True)
        return [sorted((a[1], b[1])) for a, b in sides if abs(a[0]) == abs(b[0]) == 180 * 100 and a[1] != b[1]]

    def met(place: dict) -> bool:
        seams = [on_meridian(r) for r in place["r"]]
        return any(
            s[0] < t[1] and t[0] < s[1] for i, a in enumerate(seams) for b in seams[i + 1 :] for s in a for t in b
        )

    cut = [
        place["n"][0] for place in found if place.get("r") and place["b"][2] - place["b"][0] < 360 * 100 and met(place)
    ]
    assert not cut, cut


def test_a_sea_across_the_180th_meridian_drawn_in_one_piece():
    """The Bering Sea, its larger half east of the 180th meridian: drawn as one shape, as finely
    as a sea of its size anywhere (before: a wedge across the map, its west half nine points,
    light triangles along the meridian), its name inside it."""
    import shapely

    svg = compile_svg('#map(waters: ("Bering Sea",), width: 12cm, height: 8cm)')
    (sea,) = re.findall(r'<path fill="#b5d2ec"[^>]*\sd="([^"]*)"', svg)
    assert sea.count("l ") + sea.count("v ") + sea.count("h ") >= 50
    (bering,) = [w for w in read_data(atlas_folder() / "waters.cbor") if "Bering Sea" in w["n"]]
    sea_shape = shapely.Polygon([(x / 100, y / 100) for x, y in bering["r"][0]])
    assert len(bering["r"]) == 1 and sea_shape.is_valid
    assert sea_shape.contains(shapely.Point(bering["at"][0][0] / 100, bering["at"][0][1] / 100))


def test_an_outline_across_the_180th_meridian_drawn_without_its_seam():
    """Russia, cut along the 180th meridian (Chukotka, Wrangel Island): its outline drawn
    without the seam, a line down the land along the meridian before. Seen from the pole,
    Chukotka's east (moved by 360° to Russia's side, at 190°) lost its coast's outline: a side
    beyond the meridian was taken for a seam."""
    from PIL import Image

    image = Image.open(
        io.BytesIO(
            to_png(compile_svg('#map(countries: ("Russia",), cities: ("Anadyr",), frame: "Chukotka", labels: false)'))
        )
    ).convert("L")
    (w, h) = image.size
    pixels = image.load()
    assert pixels is not None
    longest = 0  # (the longest run of dark pixels down a column)
    for x in range(w):
        run = 0
        for y in range(h):
            run = run + 1 if pixels[x, y] < 100 else 0  # type: ignore[operator]
            longest = max(longest, run)
    assert longest < h / 6, (longest, h)
    # A side on the meridian beside the other half's (either edge of the world) is a seam; one
    # with no land beyond it (Taveuni's coast, its east half too small for the atlas) is not,
    # nor one beyond the meridian
    half = "((18000, 6500), (18000, 6600), (17900, 6600))"
    other = "((-18000, 6600), (-18000, 6500), (-17900, 6500))"
    beyond = "((19000, 6500), (19000, 6600), (19100, 6600))"
    found = internals(
        f"#let (half, other, beyond) = ({half}, {other}, {beyond})\n"
        "#let seams(ring, rings) = (..ring, ring.first()).windows(2)"
        ".filter(((a, b)) => seam-side(a, b, meridian-sides(rings))).len()\n"
        "#metadata((seams(half, (half, other)), seams(other, (half, other)), seams(half, (half,)),"
        " seams(beyond, (beyond, half)))) <found>"
    )
    assert found == [1, 1, 0, 0]


def test_a_countrys_name_on_its_land_across_the_pacific():
    """A map across the 180th meridian (a route from Shanghai to Vancouver): each country's
    name on its own land, as on any map; the land was looked for a turn away from where it is
    drawn, the name put beside it with a line."""
    svg = compile_svg(
        '#map(countries: ("Canada", "China"), routes: ((legend: "R", places: ("Shanghai", "Vancouver")),))'
    )
    assert svg.count('stroke="#5a5a5a"') == 0  # (a name's line to its place: none)


def test_a_country_out_of_the_frame_is_not_named():
    """A frame cut on another place (Corsica) or a map centred on a pole: a country whose place
    the frame leaves out is not named, as a city out of it is not; its name was moved into the
    frame's corner, or onto another land (the United States written on Canada)."""
    # (France's and Spain's points out of a frame on Corsica; Italy's, central Italy's, within
    # it at 1:10m: named there, on its land)
    corsica = '#map(countries: ("France", "Spain"), frame: "Corse"'
    assert compile_svg(corsica + ")") == compile_svg(corsica + ", labels: (countries: false))")
    arctic = compile_svg('#map(pole: "north", countries: ("Canada", "United States", "Russia"))')
    assert len(_labels(arctic)) == 2  # (Canada, Russia)


def test_a_part_of_the_world_alone_names_its_countries():
    """`labels: (countries: auto)` names the countries asked when they are two or more: a part of the world
    alone (Europe) is many; it was counted as one name, its countries left unnamed."""
    europe = compile_svg('#map(countries: ("Europe",))')
    assert europe != compile_svg('#map(countries: ("Europe",), labels: (countries: false))')
    # (those whose name fits on their land at this scale: Russia, Ukraine; all with labels: (countries: true))
    assert len(_labels(europe)) >= 2 and 'stroke="#5a5a5a"' not in europe
    assert len(_labels(compile_svg('#map(countries: ("Europe",), labels: (countries: true))'))) >= 30
    assert compile_svg('#map(countries: ("France",))') == compile_svg(
        '#map(countries: ("France",), labels: (countries: false))'
    )


def test_a_parameter_of_one_name_and_a_year_written_wrong():
    """rivers, reliefs, waters: one name alone as countries takes it ("type string has no
    method map" before); a year not a whole number refused, said ("cannot compare string and
    integer" before)."""
    assert compile_svg('#map(countries: "France", rivers: "Loire", reliefs: "Alpes", waters: "Manche")') == compile_svg(
        '#map(countries: "France", rivers: ("Loire",), reliefs: ("Alpes",), waters: ("Manche",))'
    )
    with pytest.raises(Refused, match=r'year is a whole number, year: 1914, not "1914"'):
        compile_svg('#map(countries: "France", year: "1914")')


def test_a_value_under_another_spelling_of_a_city_is_that_city():
    """A city in cities and its value under another of its names ("Seville", "Séville"): one
    dot and one circle, the name as cities writes it; it was two of each, one over the other."""
    spain = '#map(countries: "Spain", cities: ("Seville",), circles: (values: ("{}": 1.5), unit: "M"))'
    svg = compile_svg(spain.replace("{}", "Séville"))
    assert svg == compile_svg(spain.replace("{}", "Seville"))
    assert len(re.findall(r'<path fill="#d62f2f"', svg)) == 1


def test_a_legends_numbers_never_carry_float_noise_and_take_their_languages_decimal_mark():
    """The legend's round number under the largest (a quarter of it, rounded down to 1, 2 or
    5 times a power of ten): 0.000005, never 4.9999999999999996e-6; a decimal comma in every
    language that writes one (Dutch, Polish, not only the page's five), a point in English."""
    rounded = internals("#metadata((0.00003, 0.3, 4000, 0.07).map(v => str(round-below(v / 4)))) <found>")
    assert rounded == ["0.000005", "0.05", "1000", "0.01"]

    def legend(lang: str) -> str:
        return compile_svg(
            f'#set text(lang: "{lang}")\n#map(cities: ("Paris",), circles: (values: ("Paris": 2.5), unit: "u"))'
        )

    assert legend("nl") == legend("de") == legend("pl") != legend("en")


def test_a_package_exports_only_what_a_document_uses():
    """`#import "@preview/notosaurus-atlas:…": *` binds map, population and the icons' only:
    it bound every helper (size, far, atlas, palette…), a document's own names shadowed."""
    for package in ("notosaurus-atlas", "notosaurus-atlas-history"):
        names = internals(
            f'#import "@preview/{package}:{VERSION}" as m\n#metadata(dictionary(m).keys().sorted()) <found>'
        )
        assert names == ["atlas-icon", "map", "map-icons", "population"], package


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


def test_a_flow_from_a_continent_leaves_from_its_side_nearest():
    """A flow from "Europe" (a continent, a relief of the atlas) left from its name's spot,
    the middle of Russia, toward West Africa, its name written there: from its spot nearest the
    other end now, its name there (a region's arrow so already: its country nearest)."""
    (at,) = _query("read-flows", ('(from: "Europe", to: "Afrique de l\'Ouest", legend: "A")',), "r.from.at")
    x, y = at[0] / 100, at[1] / 100
    assert x < 15 and y < 50, (x, y)  # (its south-west: Iberia, France)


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


def test_a_world_map_names_the_countries_its_names_fit_quickly_and_apart():
    """A world map of the five parts of the world (`labels: (countries: auto)`): some 250 countries, most
    too small for their names at that scale (Niue, Pitcairn), were all named, piled with lines,
    in 26 s. Named now only those whose name fits on their land, none over another, none with a
    line, in about the time of the map without names."""
    import time

    body = '#map(countries: ("Africa", "Americas", "Asia", "Europe", "Oceania"), width: 16cm, height: 9cm{})'
    started = time.monotonic()
    compile_svg(body.format(", labels: (countries: false)"))
    bare = time.monotonic() - started
    started = time.monotonic()
    svg = compile_svg(body.format(""))
    named = time.monotonic() - started
    labels = _labels(svg)
    assert 5 <= len(labels) <= 60 and _apart(labels)
    assert 'stroke="#5a5a5a"' not in svg  # (no line to a name)
    assert named < 3 * bare + 3, (named, bare)


def test_a_country_the_map_names_is_written_in_the_pages_language():
    """A part of the world's countries were named by the atlas's first name, its official
    French one, written as it was ("République démocratique du Congo", "États fédérés de
    Micronésie" on an English map): each now in the page's language, else English, else the
    first of the six that has one."""
    found = internals(
        '#let names(lang) = ("COD", "FSM", "ATF", "CHN").map(c => {\n'
        "  let item = atlas.countries.at(c)\n"
        '  label-of(name-in(item, "en"), item, lang) })\n'
        '#metadata(("en", "fr", "de").map(names)) <found>'
    )
    assert found == [
        ["Congo - Kinshasa", "Micronesia", "French Southern Territories", "China"],  # (CLDR's usual names)
        ["Congo - Kinshasa", "Micronésie", "Terres australes françaises", "Chine"],
        ["Kongo-Kinshasa", "Mikronesien", "Französische Süd- und Antarktisgebiete", "China"],
    ]
    svg = compile_svg('#map(countries: ("Middle Africa",), labels: (countries: true))')
    assert svg == compile_svg('#set text(lang: "en")\n#map(countries: ("Middle Africa",), labels: (countries: true))')


def _dots(svg: str) -> int:
    return len(re.findall(r'<path fill="#d62f2f"', svg))


def test_a_place_drawn_its_name_not_written():
    """A place asked as (name: "…", label: false): drawn, its name not written (a map to fill
    in: the city asked a dot alone, the others named); a whole kind's with `labels: (reliefs:
    false)`, the reliefs tinted but unnamed; `labels: true` and `false` as ever."""
    cities = '"Paris", "Lyon", "Marseille"'
    named = compile_svg(f'#map(countries: ("France",), cities: ({cities}))')
    one_quiet = compile_svg(
        '#map(countries: ("France",), cities: ("Paris", (name: "Lyon", label: false), "Marseille"))'
    )
    assert _dots(one_quiet) == _dots(named) == 3
    assert len(_labels(one_quiet)) == len(_labels(named)) - 1
    assert len(_labels(compile_svg(f'#map(countries: ("France",), cities: ({cities}), labels: false)'))) == 0

    body = '#map(countries: ("France",), cities: ("Paris",), reliefs: ("Alpes", "Pyrénées"){})'
    every = compile_svg(body.format(""))
    unnamed_reliefs = compile_svg(body.format(", labels: (reliefs: false)"))
    assert len(_labels(unnamed_reliefs)) == len(_labels(every)) - 2
    assert len(_labels(unnamed_reliefs)) == 1  # (Paris's)
    # (the reliefs still drawn: the map the same but for the names)
    assert unnamed_reliefs.count("<path") > _dots(unnamed_reliefs)

    quiet_country = compile_svg('#map(countries: ("France", (name: "Espagne", label: false)))')
    assert len(_labels(quiet_country)) == len(_labels(compile_svg('#map(countries: ("France", "Espagne"))'))) - 1


@pytest.mark.parametrize(
    "body",
    [
        '#map(cities: ((name: "Paris", label: "Lutèce"),))',
        '#map(cities: ((name: "Paris", colour: red),))',
        '#map(cities: ("Paris",), labels: (towns: false))',
        '#map(cities: ("Paris",), labels: "no")',
    ],
)
def test_a_label_asked_wrong_said(body):
    """A place's label is true or false, a kind's among the six: anything else stops the map,
    saying what it takes."""
    with pytest.raises(Refused, match="label"):
        compile_svg(body)


def _locator_corner(document):
    """Where `document`'s locator is: the red its frame adds (#d62f2f, a city's dot's red too:
    those of the map without it left out), as (right, top) halves of the map; none without."""
    from PIL import Image

    def red(svg):
        png = Image.open(io.BytesIO(to_png(svg))).convert("RGB")
        pixels = png.load()
        return png.size, {(x, y) for x in range(png.width) for y in range(png.height) if pixels[x, y] == (214, 47, 47)}

    (w, h), found = red(compile_svg(document))
    added = found - red(compile_svg(document.replace(", locator: true", "")))[1]
    if len(added) < 20:
        return None
    xs, ys = [x for x, _ in added], [y for _, y in added]
    return (sum(xs) / len(xs) > w / 2, sum(ys) / len(ys) < h / 2)


def test_a_locator_shows_where_the_map_lies_in_the_corner_it_hides_least():
    """locator: true draws a small map of the world or its part around in a corner, the map's
    frame on it in red: in the corner covering no name or dot (the Loire's cities along its
    middle: a top corner; Kenya's land north and east, its south west the lake's), refused
    when not true or false; none centred on a pole."""
    loire = _locator_corner('#map(rivers: ("Loire",), cities: ("Orléans", "Tours", "Nantes"), locator: true)')
    assert loire is not None and loire[1], loire
    assert _locator_corner('#map(countries: ("Kenya",), labels: false, locator: true)') == (False, False)
    assert _locator_corner('#map(pole: "north", countries: ("Greenland",), labels: false, locator: true)') is None
    with pytest.raises(Refused, match="locator is true"):
        compile_svg('#map(countries: ("Kenya",), locator: "yes")')


DENSE_FRANCE = (
    '#map(countries: ("France", "Germany", "Spain"),'
    ' cities: ("Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux", "Nantes", "Strasbourg", "Lille"),'
    ' rivers: ("Seine", "Loire", "Garonne", "Rhône"),'
    ' reliefs: ("Alps", "Pyrenees", "Massif Central", "Jura", "Vosges"))'
)


def test_a_dense_maps_names_never_on_one_another():
    """France with eight cities, four rivers, five reliefs and two neighbours on 8 × 7 cm: a
    relief's, a sea's or a river's name that finds no clear room is left out (the relief still
    tinted, the river still drawn), never laid over the others (it was: unreadable); a city's
    and a country's asked are always written."""
    labels = _labels(compile_svg(DENSE_FRANCE))
    assert _apart(labels)
    cities_only = _labels(
        compile_svg(DENSE_FRANCE.replace("rivers:", "labels: (rivers: false, reliefs: false), rivers:"))
    )
    assert len(labels) >= len(cities_only)  # (every city's and country's name kept)


def _size(svg):
    """An SVG's width and height in points, as Typst wrote them."""
    found = re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', svg)
    assert found, svg[:200]
    return float(found.group(1)), float(found.group(2))


def test_a_scale_bar_under_the_map_but_on_a_map_of_the_world():
    """scale: true puts a scale bar under the map (the figure taller, as wide); none on a map
    taller than 80° of latitude (the world's: no one scale holds there); refused when not
    true or false."""
    france = '#map(countries: ("France",), labels: false)'
    (w, h), (ws, hs) = _size(compile_svg(france)), _size(compile_svg(france[:-1] + ", scale: true)"))
    assert ws == w and hs > h + 10, (w, h, ws, hs)
    world = '#map(countries: ("Brazil", "Russia", "Australia", "Canada"), labels: false)'
    assert _size(compile_svg(world[:-1] + ", scale: true)")) == _size(compile_svg(world))
    with pytest.raises(Refused, match="scale is true"):
        compile_svg('#map(countries: ("France",), scale: "km")')


def test_the_parallels_the_map_crosses_drawn_and_named():
    """parallels: true draws the equator, the tropics and the polar circles the frame crosses
    (Brazil: the equator and the Tropic of Capricorn; France: none, the map unchanged), named
    in the map's language; centred on a pole, circles round it; refused when not true or
    false."""
    brazil = '#map(countries: ("Brazil",), labels: false)'
    assert compile_svg(brazil[:-1] + ", parallels: true)") != compile_svg(brazil)
    france = '#map(countries: ("France",), labels: false)'
    assert compile_svg(france[:-1] + ", parallels: true)") == compile_svg(france)
    arctic = '#map(pole: "north", countries: ("Greenland",), labels: false)'
    assert compile_svg(arctic[:-1] + ", parallels: true)") != compile_svg(arctic)
    names = internals("#metadata(PARALLELS.map(p => p.names.fr)) <found>\n")
    assert names == [
        "Équateur",
        "Tropique du Cancer",
        "Tropique du Capricorne",
        "Cercle polaire arctique",
        "Cercle polaire antarctique",
    ]
    with pytest.raises(Refused, match="parallels is true"):
        compile_svg('#map(countries: ("France",), parallels: 1)')


def test_groups_and_zones_hatched_for_a_page_in_grey():
    """`print: "bw"`: each group and zone a black pattern in place of its colour (a page
    printed in black and white), the legend's samples too; no group's colour left. A print
    other than "colour" or "bw" said."""
    body = (
        '#map(groups: ((legend: "A", countries: ("France", "Spain")), (legend: "B", countries: ("Germany",))),'
        ' zones: ((legend: "Z", regions: ("Bavaria",)),){})'
    )
    coloured = compile_svg(body.format(""))
    hatched = compile_svg(body.format(', print: "bw"'))
    assert "<pattern" in hatched and "<pattern" not in coloured

    # (the groups' and zones' colours gone: what fills the hatched map and not the coloured one
    # is black and white only)
    def fills(svg):
        return set(re.findall(r'fill="(#[0-9a-f]{6})', svg))

    assert fills(coloured) - fills(hatched)
    assert fills(hatched) - fills(coloured) <= {"#000000", "#ffffff"}
    with pytest.raises(Refused, match='print is "colour" or "bw"'):
        compile_svg('#map(countries: ("France",), print: "grey")')


def test_points_at_a_place_or_by_coordinates_with_or_without_an_icon():
    """One `points` for a mark at a place: at a city of the atlas (its dot and name, as cities
    draws it), by coordinates (a dot and the name given), with an icon instead of the dot and a
    legend saying what it stands for. A legend without an icon, a name for a place the atlas
    names, a point by coordinates with nothing to show: said."""
    city = compile_svg('#map(countries: "France", cities: "Rouen")')
    assert compile_svg('#map(countries: "France", points: ((at: "Rouen"),))') == city
    harbour = compile_svg('#map(countries: "France", points: ((at: "Rouen", icon: "harbor", legend: "Port"),))')
    assert harbour != city and harbour.count("<path") > city.count("<path")
    for body, said in [
        ('points: ((at: "Rouen", legend: "Port"),)', "a point's legend says what its icon stands for"),
        ('points: ((at: "Rouen", name: "R"),)', "named as the atlas names it"),
        ("points: ((at: (49.4, 1.1)),)", "has a name, or an icon"),
        ('points: ((at: "Rouen", label: "Port"),)', 'not "label"'),
        ('points: ((at: "Rouen", icon: "harbor"),), icon-set: none', "icon-set: none draws no icon"),
    ]:
        with pytest.raises(Refused, match=re.escape(said)):
            compile_svg(f'#map(countries: "France", {body})')


def test_a_flows_end_of_several_places_and_the_region_they_make():
    """A flow's end of several places is (places: (…), name: "…"): the region they make, its
    name written; several places without it said; the legend is the kind's."""
    gulf = compile_svg(
        '#map(flows: ((from: "India", to: (places: ("Saudi Arabia", "Kuwait"), name: "Gulf"), legend: "Oil"),))'
    )
    assert gulf.startswith("<svg")
    with pytest.raises(Refused, match=re.escape('to: (places: (…), name: "…")')):
        compile_svg('#map(flows: ((from: "India", to: ("Saudi Arabia", "Kuwait")),))')
    with pytest.raises(Refused, match='not "region"'):
        compile_svg('#map(flows: ((from: "India", to: (places: ("Kuwait",), region: "G")),))')
    with pytest.raises(Refused, match='not "kind"'):
        compile_svg('#map(flows: ((from: "India", to: "Kuwait", kind: "Oil"),))')


def test_labels_auto_true_or_false_each_kinds_and_insets_true_or_false():
    """`labels` is auto (the default: the countries' names when two or more are shown), true,
    false, or each kind's auto, true or false; `insets` true (the default) or false; anything
    else said."""
    two = '#map(countries: ("France", "Spain"){})'
    assert compile_svg(two.format("")) == compile_svg(two.format(", labels: auto"))
    assert compile_svg(two.format("")) == compile_svg(two.format(", labels: (countries: auto)"))
    assert _labels(compile_svg(two.format(", labels: (countries: false)"))) == []
    one = '#map(countries: "France"{})'
    assert len(_labels(compile_svg(one.format(", labels: (countries: true)")))) > len(
        _labels(compile_svg(one.format("")))
    )
    overseas = '#map(countries: ("France", "Martinique"), labels: false{})'
    assert compile_svg(overseas.format("")) == compile_svg(overseas.format(", insets: true"))
    assert compile_svg(overseas.format("")) != compile_svg(overseas.format(", insets: false"))
    with pytest.raises(Refused, match="insets is true"):
        compile_svg(overseas.format(", insets: auto"))
    with pytest.raises(Refused, match=r"each auto, true, false or .numbers."):
        compile_svg('#map(countries: "France", labels: (countries: "yes"))')


def test_a_name_over_a_line_or_a_dot_kept_left_out_only_over_another_name():
    """The figure bench's United States (the AI's): the Mississippi's name, with no clear spot
    beside the Appalachians, lay over a line or a dot only, readable; it was left out. A
    relief's, a river's or a sea's name is left out only when it would lie over another name:
    all eight written here."""
    svg = compile_svg(
        '#set text(lang: "fr")\n#map(countries: ("États-Unis",),'
        ' cities: ("New York", "Chicago", "Los Angeles", "La Nouvelle-Orléans"),'
        ' reliefs: ("montagnes Rocheuses", "Appalaches"), rivers: ("Mississippi", "Missouri"))'
    )
    labels = _labels(svg)
    assert len(labels) == 8
    assert _apart(labels)


def test_a_border_two_countries_share_drawn_once_on_the_same_points():
    """Two neighbours' common border was thinned by each on its own (a point within a point of
    the last one kept skipped, from wherever its ring starts): each kept other points, the
    border drawn twice a little apart, as if gone over again. Thinned now by the page's cells
    (thin), the same point kept in a cell whoever draws it, whichever way: of their common
    points, those one keeps the other keeps too, at a scale where most are left out."""
    kept = internals(
        """
#let page(code) = atlas.countries.at(code).r.map(ring => ring.map(((x, y)) => (x * 0.02pt, -y * 0.02pt)))
#let common = page("IRN").join().filter(q => page("IRQ").join().contains(q))
#let kept(code) = page(code).map(ring => thin(ring, 1)).join().filter(q => common.contains(q))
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


_SEVILLE_VALUED = 'circles: (values: ("Seville": 1), unit: "millions")'


@pytest.mark.parametrize(
    ("asked", "once"),
    [
        ('cities: ("Paris", "Paris")', 'cities: ("Paris",)'),  # the same name twice
        ('cities: ("Seville", "Séville")', 'cities: ("Seville",)'),  # two names of one city
        ('cities: ("Seville",), circles: (values: ("Séville": 1), unit: "millions")', _SEVILLE_VALUED),
        ('cities: ("Seville",), points: ((at: "Séville"),)', 'cities: ("Seville",)'),
        (f'{_SEVILLE_VALUED}, points: ((at: "Séville"),)', _SEVILLE_VALUED),
        ('circles: (values: ("Seville": 1, "Séville": 1), unit: "millions")', _SEVILLE_VALUED),
        ('points: ((at: "Seville"), (at: "Séville"))', 'cities: ("Seville",)'),
    ],
)
def test_a_city_asked_twice_drawn_once(asked, once):
    """A city asked twice, by one name or two ("Seville", "Séville"), in `cities`, a circle's
    values or `points`, or by several of them: one dot and one name, its first asking's, as
    asked once (each way kept its own cities apart, by the name written: two dots, the name
    written twice)."""
    drawn = lambda asked: compile_svg(f'#set text(lang: "en")\n#map(countries: ("Spain", "France"), {asked})')  # noqa: E731
    assert drawn(asked) == drawn(once)


def test_a_name_has_a_halo_not_a_pale_box():
    """A name was laid on a white box at 70 %: on a coloured region, a pale rectangle round it
    (Normandy's orange under its name). Its letters now drawn first in white, 1 pt thick, then
    in their colour over them: no box seen, the name still legible over a border."""
    svg = compile_svg('#map(countries: "France", regions: ("Normandie", "Bretagne"), cities: "Paris")')
    assert "#ffffffb2" not in svg
    assert re.search(r'<use [^>]*stroke="#ffffff" stroke-width="1" stroke-linecap="round" stroke-linejoin="round"', svg)
    assert len(_labels(svg)) >= 3  # (the names' places: Paris, Normandie, Bretagne)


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


def _new(svg: str, plain: str) -> set[str]:
    """The colours a map draws that the map without its marks doesn't."""
    return _colours(svg) - _colours(plain)


def test_a_colour_asked_by_its_name_for_a_group_a_zone_a_route_a_flow():
    """`colour` (the lesson's own: the Entente in blue) by one of the palette's names: a group,
    a zone, a route or a kind of flow drawn in it, as the one that colour falls to unasked; the
    others take those left, in their order."""
    france = '#map(countries: ("France", "Espagne"), labels: false, {})'
    plain = compile_svg(france.format(""))
    group = lambda name, extra="": f'(legend: "{name}", countries: ("{name}",){extra})'  # noqa: E731
    # A group asked blue: the second group's colour unasked, not the first's
    blue = compile_svg(france.format(f"groups: ({group('France', ', colour: "Blue"')},)"))
    first = compile_svg(france.format(f"groups: ({group('France')},)"))
    both = compile_svg(france.format(f"groups: ({group('Espagne')}, {group('France')})"))
    assert _new(blue, plain) != _new(first, plain) and _new(blue, plain) <= _new(both, plain)
    # A group unasked beside one asked orange (the first's): the next colour left, blue
    after = compile_svg(france.format(f"groups: ({group('Espagne')}, {group('France', ', colour: "orange"')})"))
    assert _new(after, plain) == _new(both, plain)
    # A zone asked pink: the second zone's colour unasked (the zones' blues and purple first)
    zone = lambda name, extra="": f'(legend: "{name}", regions: ("{name}",){extra})'  # noqa: E731
    pink = compile_svg(france.format(f"zones: ({zone('Meuse', ', colour: "pink"')},)"))
    two = compile_svg(france.format(f"zones: ({zone('Ain')}, {zone('Meuse')})"))
    one = compile_svg(france.format(f"zones: ({zone('Meuse')},)"))
    assert _new(pink, plain) != _new(one, plain) and _new(pink, plain) <= _new(two, plain)
    # A route and a kind of flow asked green: the same green (their ink), not the first's orange
    cities = '#map(cities: ("Lisbonne", "Calicut"), labels: false, {})'
    bare = compile_svg(cities.format(""))
    route = compile_svg(cities.format('routes: ((legend: "R", places: ("Lisbonne", "Calicut"), colour: "green"),)'))
    flow = compile_svg(cities.format('flows: ((from: "Lisbonne", to: "Calicut", legend: "F", colour: "green"),)'))
    unasked = compile_svg(cities.format('flows: ((from: "Lisbonne", to: "Calicut", legend: "F"),)'))
    assert _new(route, bare) == _new(flow, bare) != _new(unasked, bare)


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        (
            'groups: ((legend: "A", countries: "France", colour: "purple"),)',
            r"the group .A..s colour is one of the map's 8",
        ),
        (
            'groups: ((legend: "A", countries: "France", colour: "blue"),),'
            ' zones: ((legend: "Z", countries: "Espagne", colour: "blue"),)',
            r"the group .A. and the zone .Z. are both .blue.",
        ),
        (
            'routes: ((legend: "A", places: ("Lisbonne", "Calicut"), colour: "red"),'
            ' (legend: "B", places: ("Lisbonne", "Goa"), colour: "red"))',
            r"the route .A. and the route .B. are both .red.",
        ),
        (
            'flows: ((from: "Maroc", to: "France", legend: "T", colour: "red"),'
            ' (from: "Mexique", to: "États-Unis", legend: "T", colour: "blue"))',
            r"the flows of .T. are .red. and .blue.: a kind of flow is one colour",
        ),
        (
            'flows: ((from: "Maroc", to: "France", legend: "T", colour: rgb("#f00")),)',
            r"a flow of .T..s colour is one of the map's 8",
        ),
    ],
)
def test_a_colour_not_the_palettes_or_asked_twice_said(asked, said):
    """A colour the palette doesn't name (a name always read on its colours, every one told
    apart by those who see colours differently), or one colour for two marks drawn together:
    refused, said."""
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map({asked})")


def test_the_largest_cities_of_the_maps_countries():
    """cities: (largest: n): the atlas's n most populated of the map's countries (shown, grouped
    or in a zone), each named in the document's language, alone or among cities named; `each`:
    n of each country's."""
    folder, _ = _atlas_folder()
    cities = read_data(folder / "atlas.cbor")["cities"]
    biggest = lambda code, n: sorted((c for c in cities if c["c"] == code), key=lambda c: -c["p"])[:n]  # noqa: E731
    five = compile_svg('#set text(lang: "fr")\n#map(countries: "France", cities: (largest: 5))')
    # (the same map as those five named by hand, in the document's language)
    by_hand = ", ".join(f'"{c["k"][-1].upper()}"' for c in biggest("FRA", 5))  # (their Wikidata items)
    assert len(_labels(five)) == 5
    assert five == compile_svg(f'#set text(lang: "fr")\n#map(countries: "France", cities: ({by_hand}))')
    # Among cities named, and a city named that is one of them drawn once
    among = compile_svg('#map(countries: "France", cities: ("Brest", (largest: 3), "Paris"))')
    assert len(_labels(among)) == 4
    # Each country's: two countries, two each; grouped countries' too
    each = compile_svg('#map(countries: ("France", "Spain"), cities: (largest: 2, each: true))')
    assert len(_labels(each)) == 4 + 2  # (the two countries' names too)
    grouped = compile_svg(
        '#map(groups: ((legend: "G", countries: "Italy"),), cities: (largest: 3), labels: (countries: false))'
    )
    assert len(_labels(grouped)) == 3


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ("cities: (largest: 5)", r"the largest cities are the map's countries'"),
        ('countries: "France", cities: (largest: 0)', r"\(largest: 5\), or \(largest: 3, each: true\)"),
        ('countries: "France", cities: (largest: 5, of: "Spain")', r"not .of."),
    ],
)
def test_the_largest_cities_wrongly_asked_said(asked, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map({asked})")


def test_the_largest_cities_on_a_past_years_map_said():
    """A past year's map: the largest cities are today's countries', refused, said (its cities
    named)."""
    with pytest.raises(Refused, match=r"on a map of 1914, name the cities"):
        compile_svg('#map(year: 1914, countries: "France", cities: (largest: 3))', past=True)


def test_the_largest_cities_written_in_the_documents_language():
    """The largest cities' names, chosen by the map, written in the document's language as a
    city named is: Sevilla in German, never the name it was found by (Séville)."""
    spain = '#set text(lang: "{}")\n#map(countries: "Spain", cities: (largest: 3))'
    by_hand = '#set text(lang: "{}")\n#map(countries: "Spain", cities: ("Madrid", "Barcelona", "Seville"))'
    for lang in ("de", "en", "fr"):
        assert compile_svg(spain.format(lang)) == compile_svg(by_hand.format(lang)), lang


def test_places_marked_by_numbers_in_place_of_their_names():
    """An exercise's map ("what is river 2?"): labels: "numbers" (or a kind's) marks each place
    by the next number, in the kinds' order (countries, cities, regions, rivers, reliefs,
    waters) then the places', in place of its name; the same map as each asked its number
    (label: 2); a number asked kept, the others the ones left; never the names."""
    numbered = compile_svg(
        '#map(countries: "France", cities: ("Paris", "Lyon"), rivers: ("Seine", "Loire"), labels: "numbers")'
    )
    by_hand = compile_svg(
        '#map(countries: (name: "France", label: 1), cities: ((name: "Paris", label: 2), (name: "Lyon", label: 3)),'
        ' rivers: ((name: "Seine", label: 4), (name: "Loire", label: 5)))'
    )
    named = compile_svg('#map(countries: "France", cities: ("Paris", "Lyon"), rivers: ("Seine", "Loire"))')
    assert numbered == by_hand != named
    assert len(_labels(numbered)) == 5  # (France's mark too: a single country never named by its name)
    # A kind's numbers, a number asked kept, the next left to the others
    kind = compile_svg('#map(rivers: ((name: "Loire", label: 1), "Seine", "Rhône"), labels: (rivers: "numbers"))')
    hand = compile_svg(
        '#map(rivers: ((name: "Loire", label: 1), (name: "Seine", label: 2), (name: "Rhône", label: 3)))'
    )
    assert kind == hand
    # A letter, and a place left unwritten (label: false) numbered by no kind's
    letters = compile_svg('#map(cities: ((name: "Paris", label: "A"), (name: "Lyon", label: false), "Lille"))')
    assert len(_labels(letters)) == 2


def test_marks_never_left_out_on_a_dense_map():
    """The dense France (whose reliefs' and rivers' names yield to the others'), numbered: a
    mark is the question, every place's written, apart."""
    labels = _labels(compile_svg(DENSE_FRANCE.replace("))", '), labels: "numbers")', 1)))
    assert len(labels) == 3 + 8 + 4 + 5
    assert _apart(labels)


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ('cities: ((name: "Paris", label: 0),)', r"label: 2\): a number or a letter in its place"),
        ('cities: ((name: "Paris", label: "Paris"),)', r"label: 2\): a number or a letter in its place"),
        ('cities: "Paris", labels: "number"', r"labels is auto, true, false, .numbers."),
        ('cities: "Paris", labels: (cities: "letters")', r"each auto, true, false or .numbers."),
    ],
)
def test_marks_wrongly_asked_said(asked, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map({asked})")


DENSITIES = (
    '"France": 119, "Spain": 94, "Portugal": 112, "Italy": 196, "Germany": 233, "Belgium": 380,'
    ' "Netherlands": 420, "Switzerland": 215, "Austria": 108, "Poland": 123'
)


def test_shades_a_value_by_country_in_classes_light_to_dark():
    """shades (a choropleth): each country's value in its class's shade, light to dark, the
    classes' bounds in the legend with the unit. Four classes of about as many countries each by
    default, their bounds rounded to two figures; the lesson's own bounds by breaks."""
    shaded = lambda values, extra="": compile_svg(  # noqa: E731
        f'#map(shades: (values: ({values}), unit: "inhabitants per km²"{extra}), labels: false)'
    )
    # The same classes, the same map; a value across a bound, another
    assert shaded('"France": 10, "Spain": 60', ", breaks: (50,)") == shaded(
        '"France": 20, "Spain": 70', ", breaks: (50,)"
    )
    assert shaded('"France": 10, "Spain": 60', ", breaks: (50,)") != shaded(
        '"France": 60, "Spain": 60', ", breaks: (50,)"
    )
    # Four classes by default: bounds at the quartiles, rounded (112 → 110, 196 → 200, 233 → 230)
    assert shaded(DENSITIES) == shaded(DENSITIES, ", breaks: (110, 200, 230)")
    assert shaded(DENSITIES, ", classes: 2") == shaded(DENSITIES, ", breaks: (200,)")
    # The shades: four new fills
    fills = set(_fills(shaded(DENSITIES))) - set(
        _fills(compile_svg('#map(countries: ("France", "Poland"), labels: false)'))
    )
    assert len(fills) == 4
    # In black and white: four greys
    bw = compile_svg(f'#map(shades: (values: ({DENSITIES}), unit: "u"), print: "bw", labels: false)')
    new = set(_fills(bw)) - set(
        _fills(compile_svg('#map(countries: ("France", "Poland"), print: "bw", labels: false)'))
    )
    assert len(new) == 4 and all(f[1:3] == f[3:5] == f[5:7] for f in new), new


def test_shades_by_region():
    """A country's regions shaded by their values (France's régions), the country shown."""
    plain = compile_svg('#map(countries: "France", labels: false)')
    shaded = compile_svg(
        '#map(countries: "France", shades: (values: ("Bretagne": 3.4, "Île-de-France": 12.3, "Corse": 0.35),'
        ' unit: "millions", breaks: (1, 4, 8)), labels: false)'
    )
    assert len(set(_fills(shaded)) - set(_fills(plain))) == 4  # (the legend's every class, three on the map)


@pytest.mark.parametrize(
    ("shades", "said"),
    [
        ('(values: ("France": 1),)', r"shades is \(values: "),
        ('(values: ("France": "many"), unit: "u")', r"values not"),
        ('(values: ("France": 1), unit: "u", classes: 7)', r"classes not 7"),
        ('(values: ("France": 1), unit: "u", breaks: (5, 2))', r"breaks \(one to five numbers, rising\)"),
        ('(values: ("France": 1), unit: "u", breaks: (5,), classes: 2)', r"classes or breaks, not both"),
        ('(values: ("France": 1), unit: "u", colours: "red")', r"not .colours."),
        ('(values: ("Atlantis": 1), unit: "u")', r"no country called .Atlantis."),
    ],
)
def test_shades_wrongly_asked_said(shades, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map(shades: {shades})")


def test_a_country_both_grouped_and_shaded_said():
    with pytest.raises(Refused, match=r".France. is in a group and has a shade"):
        compile_svg('#map(groups: ((legend: "G", countries: "France"),), shades: (values: ("France": 1), unit: "u"))')


def _geojson(value: dict) -> str:
    """A GeoJSON object as a document reads it from its file (json(bytes(…)))."""
    import json

    return "json(bytes(" + json.dumps(json.dumps(value)) + "))"


def _dashed_path_length(svg: str) -> float:
    """How long every dashed path is (a zone's outline, its legend's sample: 34pt), whatever
    its segments (h, v, l)."""
    total = 0.0
    for d in re.findall(r'<path[^>]*stroke-dasharray="[^"]*"[^>]*\sd="([^"]+)"', svg):
        for kind, a, b in re.findall(r"([hvl]) ([-\d.]+)(?: ([-\d.]+))?", d):
            total += abs(float(a)) if kind in "hv" else (float(a) ** 2 + float(b) ** 2) ** 0.5
    return total


TEXT_POINT = {"type": "Polygon", "coordinates": [[["a", 1], [2, 2], [3, 3]]]}
SQUARE = [[5.5, 43.5], [7.5, 43.5], [7.5, 45.5], [5.5, 45.5], [5.5, 43.5]]
HOLE = [[6.2, 44.2], [6.8, 44.2], [6.8, 44.8], [6.2, 44.8], [6.2, 44.2]]


def test_a_zone_of_ones_own_shape_geojson_holes_and_parts():
    """zones' shape: a GeoJSON of one's own (a range, a site), as the document reads it from its
    file: tinted and outlined dashed as a zone, a hole left out (its edge outlined too), each
    part of a MultiPolygon, a Feature's or a FeatureCollection's; the map framed on it."""
    zone = lambda shape: compile_svg(  # noqa: E731
        f'#map(countries: "France", zones: ((legend: "Z", shape: {_geojson(shape)}),), labels: false)'
    )
    square = zone({"type": "Polygon", "coordinates": [SQUARE]})
    holed = zone({"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [SQUARE, HOLE]}})
    two = zone(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "MultiPolygon",
                        "coordinates": [[SQUARE], [[[2.5, 42.6], [3.2, 42.6], [3.2, 43.2], [2.5, 42.6]]]],
                    },
                }
            ],
        }
    )
    assert 0 < _dashed_path_length(square) < _dashed_path_length(holed) and _dashed_path_length(
        square
    ) < _dashed_path_length(two)
    # Framed on it, alone: a zone far from any country asked (Madagascar's)
    madagascar = _geojson({"type": "Polygon", "coordinates": [[[44, -25], [50, -25], [50, -12], [44, -25]]]})
    alone = compile_svg(f'#map(zones: ((legend: "Z", shape: {madagascar}),), labels: false)')
    assert _dashed_path_length(alone) > 34 + 50  # (its outline, beyond the legend's sample)


def test_a_line_of_ones_own_shape_is_the_line_through_its_points():
    """lines' shape: a GeoJSON LineString, longitudes then latitudes, is the same line as
    through its points (latitudes then longitudes); a MultiLineString's parts each a line, the
    legend naming it once."""
    points = [[-1.55, 47.2], [0.7, 47.4], [2.35, 48.85], [4.85, 45.75]]
    through = ", ".join(f"({lat}, {lon})" for lon, lat in points)
    by_points = compile_svg(f'#map(countries: "France", lines: ((name: "L", through: ({through}), style: "road"),))')
    line = _geojson({"type": "LineString", "coordinates": points})
    shaped = compile_svg(f'#map(countries: "France", lines: ((name: "L", shape: {line}, style: "road"),))')
    assert shaped == by_points
    multi = {"type": "MultiLineString", "coordinates": [points[:2], points[2:]]}
    parts = compile_svg(f'#map(countries: "France", lines: ((name: "L", shape: {_geojson(multi)}, style: "road"),))')
    assert parts != shaped and parts.count("#c2410c") >= 2


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ('zones: ((legend: "Z", shape: "loup.geojson"),)', r"a shape is GeoJSON, json"),
        (f'zones: ((legend: "Z", shape: {_geojson({"type": "Point", "coordinates": [2, 48]})}),)', r"not a .Point."),
        (f'lines: ((name: "L", shape: {_geojson({"type": "Polygon", "coordinates": [SQUARE]})}),)', r"not a .Polygon."),
        ('lines: ((name: "L", through: ((1, 2), (3, 4)), shape: "x"),)', r"its points or has a shape, not both"),
        (
            f'zones: ((legend: "Z", shape: {_geojson(TEXT_POINT)}),)',
            r"a point is \(latitude, longitude\)",
        ),
    ],
)
def test_a_shape_wrongly_given_said(asked, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: "France", {asked})')


def test_a_north_arrow_under_the_map_beside_its_scale():
    """north: true, a north arrow under the map, on its right (beside the scale when asked): the
    map itself unchanged, its scale alone as ever; refused on a map centred on a pole (its north
    toward the pole), and anything but true or false."""
    body = '#map(countries: "France", labels: false{})'
    plain, north = compile_svg(body.format("")), compile_svg(body.format(", north: true"))
    scale, both = compile_svg(body.format(", scale: true")), compile_svg(body.format(", scale: true, north: true"))
    height = lambda svg: float(re.search(r'height="([\d.]+)pt"', svg).group(1))  # noqa: E731
    assert height(north) > height(plain) and north != plain
    assert both not in (scale, north) and height(both) >= height(scale)
    # (the scale alone: as before north was)
    assert scale.count("<path") == compile_svg(body.format(", scale: true, north: false")).count("<path")
    with pytest.raises(Refused, match=r"no one north"):
        compile_svg('#map(countries: "Norway", pole: "north", north: true)')
    with pytest.raises(Refused, match=r"north is true .* or false, not .yes."):
        compile_svg('#map(countries: "France", north: "yes")')
