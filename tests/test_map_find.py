"""notosaurus-atlas: places found by any name (a country, a city, a region, by its code, its
usual or former name, in any of the page's languages), history's places, and what the atlas
lacks said, never guessed (atlas_typst: how a map is drawn here)."""

import json
import re

import pytest
from atlas_typst import ROOT, Refused, compile_svg, land, read_data
from map_helpers import _atlas_folder, _atlas_value, _query, _ways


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
    """Every one of Natural Earth's populated places: the capitals, every first-level
    division's (Rennes, a région's; Turku; Sacramento, a state's), a country's other capitals
    (The Hague, Kyoto), the largest cities (Bonn), and the towns a lesson names however small
    (Versailles, Calais, Inverness, Kirkwall): a lesson's cities were refused, left out of its
    map. A name of two ("Londonderry/Derry") found by each."""
    body = '#map(countries: ("France", "Germany"), cities: ("Paris", "Rennes", "Bonn"), labels: false)'
    assert compile_svg(body).startswith("<svg")
    for name in ("Turku", "Sacramento", "The Hague", "Kyoto", "Versailles", "Calais", "Inverness", "Kirkwall"):
        assert compile_svg(f'#map(cities: ("{name}",), labels: false)').startswith("<svg"), name
    for name in ("Derry", "Londonderry"):
        assert compile_svg(f'#map(countries: "United Kingdom", cities: ("{name}",))').startswith("<svg"), name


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


def test_the_places_of_lessons_that_are_no_towns_found():
    """Sites of prehistory and history, and the places of geography lessons that are no towns
    (an airport, a port, a business district, a technopole, a spaceport), by their names in the
    page's languages and as a lesson writes them (Wikidata's, and those it lacks)."""
    for name in (
        "Lascaux",
        "grotte Chauvet",
        "Carnac",
        "Stonehenge",
        "Cnossos",
        "Mycènes",
        "Machu Picchu",
        "Mont-Saint-Michel",
        "Lépante",
        "Lepanto",
        "Gorée",
        "Pearl Harbor",
        "Omaha Beach",
        "Tchernobyl",
        "Roissy",
        "Fos-sur-Mer",
        "La Défense",
        "Sophia Antipolis",
        "Rungis",
        "Kourou",
        "centre spatial guyanais",
        "Silicon Valley",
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


def test_a_region_needs_its_country_and_a_name_the_atlas_has():
    with pytest.raises(Refused, match=r"put it in countries"):
        compile_svg('#map(regions: ("Bretagne",))')
    with pytest.raises(Refused, match=r"no region called .Atlantis."):
        compile_svg('#map(countries: ("France",), regions: ("Atlantis",))')
    with pytest.raises(Refused, match=r"no river called .Trifouille."):
        compile_svg('#map(countries: ("France",), rivers: ("Trifouille",))')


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
    import atlas_download

    kept = json.loads(atlas_download.HISTORY_FILE.read_text(encoding="utf-8"))
    assert [p["title"] for p in kept] == [title for title, _ in atlas_download.HISTORY]
    assert all(p["n"] and len(p["xy"]) == 2 for p in kept)


def test_a_place_said_with_its_country():
    """A place followed by its country after a comma is taken in that country; one the atlas
    lacks there is said, its country offered (never a namesake elsewhere, never guessed)."""
    (way,) = _ways('(legend: "A", places: ("Madrid", "Valencia, Venezuela"), by: "land")')
    assert way[-1][0] < -60  # Venezuela's, not Spain's
    # (one the atlas lacks there: said, the country offered, never El Salvador's capital)
    with pytest.raises(Refused, match=r"no place called .San Salvador. in Bahamas.*name the country"):
        compile_svg('#map(routes: ((legend: "A", places: ("Lisbonne", "San Salvador, Bahamas")),))')
    compile_svg('#map(cities: ("Valencia, Venezuela",))')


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


def test_a_region_that_is_a_country_shown_as_one():
    """« Danemark par le Groenland »: the AI put Greenland among Denmark's regions, but the
    atlas has it as a country of its own, and the map was refused (the Arctic drawn by hand)."""
    body = '#map(pole: "north", countries: ("Danemark", "États-Unis"), regions: ("Groenland", "Alaska"))'
    assert compile_svg(body).startswith("<svg")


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


@pytest.mark.parametrize("place", ["Éphèse", "Dunhuang", "Bethléem"])
def test_more_places_of_history_lessons(place):
    """Places the syllabus names that the atlas lacked (Éphèse for Christianity's spread,
    Dunhuang on the Silk Road): the map refused them, then fell back to a drawing."""
    assert compile_svg(f'#map(cities: ("{place}",))').startswith("<svg")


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


def test_a_city_found_by_its_names_as_the_file_has_them():
    """A city asked by name was sought through all the atlas's seven thousand, for each name
    (a third of a second on a map of Europe's 24 capitals); found by its names' index, made
    once: each name its cities, all those of that name in the file's order, no other."""
    folder, _ = _atlas_folder()
    index: dict[str, list[int]] = {}
    for i, c in enumerate(read_data(folder / "atlas.cbor")["cities"]):
        for key in dict.fromkeys(c["k"]):
            index.setdefault(key, []).append(i)
    assert _atlas_value("city-keys()") == index


def test_a_far_land_asked_as_a_region_is_drawn():
    """Greenland among Denmark's regions framed the map westward, on the sea, Greenland itself
    left out (the frame's crop for a land far larger than the others, meant for Russia beside
    Europe, cut it to its part nearest Denmark: sea). On one map (`insets: false`), a land away
    from the others is framed whole: the map as wide as Greenland and Denmark. (Equirectangular:
    the frame's crop is the projection's business of none; on a conic the frame is the cone's.)"""

    def aspect(svg):
        w, h = (float(v) for v in re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
        return w, h

    plain = ', projection: "equirectangular"'
    both = compile_svg(f'#map(countries: ("Danemark",), regions: ("Groenland",), insets: false, labels: false{plain})')
    width, height = aspect(both)
    assert height > 0.8 * width  # (Greenland's 30 degrees of latitude, not a band of sea)
    assert both == compile_svg(f'#map(countries: ("Danemark", "Groenland"), insets: false, labels: false{plain})')


def test_a_parameter_of_one_name_and_a_year_written_wrong():
    """rivers, reliefs, waters: one name alone as countries takes it ("type string has no
    method map" before); a year not a whole number refused, said ("cannot compare string and
    integer" before)."""
    assert compile_svg('#map(countries: "France", rivers: "Loire", reliefs: "Alpes", waters: "Manche")') == compile_svg(
        '#map(countries: "France", rivers: ("Loire",), reliefs: ("Alpes",), waters: ("Manche",))'
    )
    with pytest.raises(Refused, match=r'year is a whole number, year: 1914, not "1914"'):
        compile_svg('#map(countries: "France", year: "1914")')
    # (checked before the largest cities compare it with today's: "cannot compare string and
    # integer" there before)
    with pytest.raises(Refused, match=r'year is a whole number, year: 1914, not "1914"'):
        compile_svg('#map(countries: "France", year: "1914", cities: ((largest: 3),))')


def test_a_peak_two_share_the_name_of_is_the_higher():
    """A name two peaks share (La Soufrière, Mount Olympus), no country of the map holding
    either: the higher (Natural Earth's elevation), never the file's order (Montserrat's Soufrière
    Hills before Guadeloupe's La Soufrière); a map showing one of them, its own as ever."""
    from atlas_typst import internals

    found = lambda name, near="none": internals(  # noqa: E731
        '#let r = { let read = places-file("reliefs.cbor"); () => read }\n'
        f'#metadata(in-lookup(r, "{name}", "relief", {near}).at) <found>'
    )
    assert found("La Soufrière") == [[-6166, 1604]]  # (Guadeloupe's, 1,467 m)
    assert found("mont Olympe") == [[2235, 4008]]  # (Greece's, 2,917 m)
    # (Saint Vincent shown: its own)
    assert found("La Soufrière", "(-6130, 1300, -6100, 1340)") == [[-6118, 1335]]
