"""notosaurus-atlas-history: a past year's map (its `year`, from 1810 to 1991), the present's
map given the borders of then; the past's states, their names and refusals, empires and colonies
(atlas_typst: how a map is drawn here)."""

import functools
import io
import itertools
import json
import math
import re
import sys

import cbor2
import pytest
from atlas_typst import (
    PAST,
    ROOT,
    VERSION,
    Refused,
    arced,
    atlas_folder,
    compile_svg,
    internals,
    land,
    read_data,
    to_png,
    unpacked,
)
from map_helpers import _apart, _atlas_value, _labels
from PIL import Image

sys.path.insert(0, str(ROOT / "tools"))
import atlas_archives
import atlas_past


def test_a_past_years_states_with_their_borders_then():
    """1914's alliances and the Cold War's blocs: the atlas had today's countries only, the
    Austro-Hungarian Empire, the Soviet Union or East Germany drawn as Austria, Russia or
    nothing. A map's `year` draws that time's states (OpenHistoricalMap), named then in the
    page's languages, by their short names too (« RDA », « Allemagne » in 1914)."""

    for names in (("Autriche-Hongrie", "Austria-Hungary", "Österreich-Ungarn"), ("URSS", "Union soviétique", "USSR")):
        year = 1914 if "Autriche" in names[0] else 1960
        drawn = {compile_svg(f'#map(year: {year}, countries: ("{n}",), labels: false)', past=True) for n in names}
        assert len(drawn) == 1
    # the German Empire's borders are not today's Germany's; 1914's lasts the war
    today = compile_svg('#map(countries: ("Allemagne",), labels: false)', past=True)
    then = {compile_svg(f'#map(year: {y}, countries: ("Allemagne",), labels: false)', past=True) for y in (1914, 1918)}
    assert len(then) == 1 and today not in then
    assert compile_svg('#map(year: 1985, countries: ("RDA", "RFA"), labels: false)', past=True)
    # today's from 1992
    assert compile_svg('#map(year: 2005, countries: ("Allemagne",), labels: false)', past=True) == today
    with pytest.raises(Refused, match="Autriche-Hongrie"):
        compile_svg('#map(countries: ("Autriche-Hongrie",))', past=True)  # today's atlas: no such country


@pytest.mark.parametrize(
    ("year", "states"),
    [
        (1815, ("Prusse", "Empire d'Autriche", "royaume uni des Pays-Bas", "Empire russe", "Royaume-Uni")),
        (1866, ("Italie", "Prusse", "Empire d'Autriche", "royaume de Bavière")),
        (1880, ("Empire allemand", "Autriche-Hongrie", "Italie", "Algérie")),
        (1900, ("Afrique-Occidentale française", "Éthiopie", "Afrique orientale allemande")),
        (1923, ("URSS", "république de Weimar", "Tchécoslovaquie", "Yougoslavie", "Pologne")),
        (1938, ("Troisième Reich", "Tchécoslovaquie", "URSS")),
        (1939, ("Troisième Reich", "Pologne", "Slovaquie", "Hongrie", "Lituanie", "Estonie", "URSS", "Espagne")),
        (1940, ("régime de Vichy", "Croatie")),
        (1942, ("Allemagne", "régime de Vichy", "Slovaquie", "Hongrie", "Croatie", "Mandchoukouo")),
        (1946, ("zone d'occupation soviétique en Allemagne", "zone d'occupation française en Allemagne", "Autriche")),
        (1960, ("RDA", "RFA", "Algérie", "Angola", "Chine")),
        (1989, ("RDA", "RFA", "URSS", "Tchécoslovaquie", "Yougoslavie")),
        (1990, ("Allemagne", "URSS", "Tchécoslovaquie", "Yougoslavie", "Namibie", "Yémen")),
        (1991, ("Allemagne", "URSS")),
        # (states OpenHistoricalMap lacks: tools/atlas-past-fills.json)
        (1900, ("Khedivate of Egypt", "Emirate of Jabal Shammar", "Wadai Sultanate")),
        (1914, ("Emirate of Nejd and Hasa", "Emirate of Jabal Shammar", "Imamate of Oman")),
        (1925, ("Kingdom of Hejaz", "Sultanate of Nejd", "Kingdom of Yemen")),
        (1946, ("Groenland",)),
        (1960, ("États-Unis", "Porto Rico", "Niger")),
        (1812, ("France", "Empire russe", "duché de Varsovie", "Bavière", "Westphalie", "Naples", "Suisse", "Espagne")),
        (1812, ("Nassau", "grand-duché de Francfort", "grand-duché de Wurtzbourg", "Emirate of Diriyah", "Oyo Empire")),
        (1830, ("Belgique", "Grèce", "Pays-Bas", "Mexique", "Brésil", "Argentine", "Chili", "Pérou", "Venezuela")),
        (1840, ("Texas", "Mexique", "Nouvelle-Grenade", "Haïti", "Bas-Canada", "Empire sikh", "Cracovie", "Algérie")),
        (1847, ("Monarchie de Juillet", "Luxembourg", "Lucques", "Siam", "Amérique russe")),
        (1850, ("Piémont-Sardaigne", "Deux-Siciles", "Toscane", "États pontificaux", "Bavière", "Hanovre", "Pologne")),
        (1850, ("Deuxième République", "Danemark", "Canada", "Inde britannique", "Emirate of Nejd", "Bamana Empire")),
        (1815, ("Congress Poland", "Kingdom of Bavaria", "Durrani Empire", "Sikh Empire", "Kingdom of Nepal")),
        (1866, ("Tukulor Empire", "Zulu Kingdom", "Emirate of Nejd", "Sultanate of Darfur", "Mthwakazi")),
        (1880, ("Turkish-Egyptian Sudan", "Wassoulou Empire", "Ethiopian Empire", "Bornu Empire")),
    ],
)
def test_the_years_of_history_lessons(year, states):
    """The Congress of Vienna's Europe, Italy made, after Germany's unity, Africa partitioned,
    between the wars, before the war, its eve, Europe under Germany, Germany's zones, the Cold War,
    Germany one again:
    every year from 1810 to 1991, its states by their names then or their short names (a
    kingdom of Hungary « Hongrie », the Ethiopian Empire « Éthiopie »: the country of today
    each mostly is)."""
    names = ", ".join(f'"{s}"' for s in states)
    assert compile_svg(f"#map(year: {year}, countries: ({names},))", past=True).startswith("<svg")


@pytest.mark.parametrize(
    ("year", "land", "ruler"),
    [
        (1880, "Algérie", "France"),
        (1960, "Angola", "Portugal"),
        (1942, "Taïwan", "Japon"),
        (1942, "Corée", "Japon"),
        (1914, "Égypte", "Royaume-Uni"),
        (1946, "Groenland", "Danemark"),
        (1960, "Porto Rico", "États-Unis"),
        (1914, "Indochine française", "France"),
        (1880, "Sénégal", "France"),
    ],
)
def test_a_land_a_state_ruled_far_from_its_own_is_its(year, land, ruler):
    """Algeria was France's departments, Angola Portugal's province: OpenHistoricalMap draws
    them as part of France or Portugal, and « Algérie » was no state of 1960. A state's land
    far from its own, on another of today's countries, is a land it ruled named as that
    country (Korea, two countries today: « Corée »). Egypt, which OHM lacks in 1914, and
    Senegal in 1880 (« Sénégal », French Senegal), from tools/atlas-past-fills.json, with their
    ruler; French
    Indochina, which says nowhere whose it was, France's (RULED)."""
    expression = (
        f"{{ let all = year-borders({year}, past-borders); "
        f"let at(n) = find-country(n, states: () => all, year: {year}); "
        f'all.at(at("{land}")).at("o", default: none) == at("{ruler}") }}'
    )
    assert _past_value(expression)


def test_a_country_of_its_own_is_nobodys_colony():
    """OpenHistoricalMap says Kenya's republic (1985) a colony of the British Empire: a state
    that says it was a country, not a colony, ruled by none; Jamaica's colony (1914) still
    the United Kingdom's."""
    expression = (
        "{ let all = year-borders(1985, past-borders); "
        'all.at(find-country("Kenya", states: () => all, year: 1985)).at("o", default: none) }'
    )
    assert _past_value(expression) is None
    expression = (
        "{ let all = year-borders(1914, past-borders); "
        'all.at(find-country("Jamaïque", states: () => all, year: 1914)).at("o", default: none) }'
    )
    assert _past_value(expression) is not None


@pytest.mark.parametrize(
    ("year", "land", "ruler"),
    [
        (1948, "Pakistan", None),  # (August 1947: no British Raj any more)
        (1955, "Congo belge", "Belgique"),  # (independent on 30 June 1960)
        (1955, "Nigeria", "Royaume-Uni"),  # (an "autonomous federation" for OHM: RULED)
        (1960, "Algérie", "France"),
        (1963, "Algérie", None),  # (5 July 1962: Wikidata's « part of France » ended then)
        (1963, "Nigeria", None),
        (1963, "Kenya", "Royaume-Uni"),  # (12 December 1963)
        (1965, "Kenya", None),
        (1965, "Zambie", None),  # (24 October 1964)
        (1972, "Bangladesh", None),
        (1972, "Angola", "Portugal"),
        (1976, "Angola", None),  # (11 November 1975)
    ],
)
def test_decolonisation_drawn_year_by_year(year, land, ruler):
    """Decolonisation, its waves a layer each since 1945 (a year drawn by its layer's day, a few
    years at most: 1955 was 1960's, after the Congo's independence, and 1965 still had French
    Algeria): each land free, or still ruled, as it was then."""
    owner = f'all.at(find-country("{land}", states: () => all, year: {year})).at("o", default: none)'
    expected = "none" if ruler is None else f'find-country("{ruler}", states: () => all, year: {year})'
    expression = f"{{ let all = year-borders({year}, past-borders); {owner} == {expected} }}"
    assert _past_value(expression)


def test_a_colonial_empire_is_its_ruler_and_every_land_it_ruled():
    """A colonial empire's map (1914) as a group `empire: "France"`: the ruler and its colonies
    and protectorates (OHM's colony_of, Wikidata's « part of », a colony's name: « German
    East Africa »), never a colony listed by hand."""
    groups = '((legend: "E", empire: "France"), (legend: "A", empire: "Allemagne"))'
    expression = (
        f"read-groups({groups}, states: () => year-borders(1914, past-borders), year: 1914)"
        ".at(0).map(g => g.countries.map(c => year-borders(1914, past-borders).at(c).n))"
    )
    french, german = ({name for names in group for name in names} for group in _past_value(expression))
    assert {"France", "French West Africa", "Algeria", "French protectorate in Morocco"} <= french
    assert {"German Empire", "Kamerun", "Togoland", "German East Africa"} <= german and "Kamerun" not in french


def test_a_past_years_states_are_places_of_flows():
    """A flow between the Cold War's states (East Germany's refugees to West Germany): from
    each state's inmost point, as a country of today; « RDA » was no place for a flow."""
    flow = '#map(year: 1960, countries: ("RDA", "RFA"), flows: ((from: "RDA", to: "RFA", legend: "réfugiés"),))'
    assert compile_svg(flow, past=True).startswith("<svg")


@pytest.mark.parametrize(
    ("year", "places"),
    [
        (1914, ("France", "Algérie")),
        (1914, ("Royaume-Uni", "Inde")),
        (1960, ("RFA", "Brésil")),
        (1914, ("Autriche-Hongrie", "Égypte")),  # (its coast, Trieste's and Dalmatia's)
    ],
)
def test_a_past_state_by_the_sea_is_a_sea_routes_place(year, places):
    """A sea route between states of then (France to Algeria in 1914) goes from each state's
    coast, as between countries of today: a past state was "not by the sea", the nodes off
    the coasts known for today's countries alone."""
    route = f'#map(year: {year}, routes: ((legend: "A", places: {places!r}, by: "sea"),))'.replace("'", '"')
    assert compile_svg(route, past=True).startswith("<svg")


def test_a_past_states_coast_nodes_shipped_light_and_read_back():
    """A past state's nodes off its coast are shipped as differences (a few bytes each, not a
    node's number) and read back as they were made; a state with none, none."""
    layer = {"year": 1914, "countries": {"A": {"k": ["a"]}, "B": {"k": ["b"]}}}
    shipped = atlas_archives.with_ways(layer, {"A": {"s": [3519, 24141, 24142, 24146], "p": [1, 2, 3519]}})
    assert shipped["countries"]["A"] == {"k": ["a"], "s": [3519, 20622, 1, 4], "p": [1, 2, 3519]}
    assert shipped["countries"]["B"] == {"k": ["b"]}
    read = internals("#metadata(coast-nodes((3519, 20622, 1, 4))) <found>")
    assert read == [3519, 24141, 24142, 24146]


@pytest.mark.parametrize(
    ("year", "state"),
    [(1914, "Suisse"), (1925, "Hongrie"), (1960, "Tchécoslovaquie"), (1925, "Autriche"), (1914, "royaume de Serbie")],
)
def test_a_past_state_with_no_coast_is_no_sea_routes_place(year, state):
    """A state of then with no coast (Switzerland, Hungary after 1920) refused for a sea route,
    said, never drawn from its inmost point over the land, nor from the sea nearest it (Austria
    after 1918, within a degree of the Gulf of Trieste, was by the sea)."""
    route = f'#map(year: {year}, routes: ((legend: "A", places: ("{state}", "Lisbonne"), by: "sea"),))'
    with pytest.raises(Refused, match=f".{state}. is not by the sea"):
        compile_svg(route, past=True)


@pytest.mark.parametrize(
    ("body", "said"),
    [
        ('#map(year: 1789, countries: ("France",))', "no borders of 1789"),
        ('#map(year: 1914, countries: ("France",), regions: ("Bretagne",))', "no regions on a map of a past year"),
        ('#map(groups: ((legend: "E", empire: "France"),))', "an empire is a past year's"),
        ('#map(year: 1914, countries: ("Tchécoslovaquie",))', "no state called"),
    ],
)
def test_a_past_year_the_atlas_lacks_said_never_drawn_wrong(body, said):
    """Another time than the atlas's years (1789, before 1810) refused, said, rather than drawn
    with the borders of another; a state that didn't exist then refused too."""
    with pytest.raises(Refused, match=said):
        compile_svg(body, past=True)


def test_the_past_states_names_kept_as_listed():
    """tools/atlas-borders.json (what Wikidata gave the past states, kept: the same atlas
    whatever day it is made) has every name ALSO and ITEMS go by (or OHM's own, for a state
    Wikidata lacks: RULED's): a state Wikidata renamed would lose its short names (« URSS »,
    « Allemagne ») without a word."""
    import sys

    sys.path.insert(0, str(ROOT / "tools"))

    kept = json.loads(atlas_past.BORDERS_FILE.read_text(encoding="utf-8"))
    english = {item["en"] for item in kept["items"].values()} | set(kept["articles"])
    assert set(atlas_past.ALSO) <= english | set(atlas_past.RULED) | set(atlas_past.OHM_ONLY)
    assert all(kept["articles"].get(article) for _, article in atlas_past.ITEMS.values())


def _past_value(expression: str):
    """What the atlas's map function computes with the history's internals, read back."""
    return _atlas_value(expression, past=True)


@functools.cache
def _past_states(year: int) -> dict:
    """A year's states as the atlas ships them (borders/<year>.cbor in its archive), read once a
    process: never changed by a test."""
    return read_data(atlas_folder(PAST) / "borders" / f"{year}.cbor")["countries"]


def _holding(states: dict, lon: float, lat: float) -> list[str]:
    """The names (the first of each) of the states whose rings hold a point."""
    x, y = lon * 100, lat * 100

    def within(ring):
        inside = False
        for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1], strict=True):
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                inside = not inside
        return inside

    return [s["n"][0] if s["n"] else "" for s in states.values() if any(within(r) for r in s["r"])]


def test_a_federation_keeps_its_colonies_land():
    """French West Africa in 1914 was no more than a piece of today's Niger: OpenHistoricalMap
    draws its colonies over it (Upper Senegal and Niger, Mauritania), and each, lying in it,
    was taken from it. A land lying in another of the same empire is a part of it, the
    federation whole; a state lying in another's (Manchukuo in China) still taken from it."""
    then = _past_states(1914)
    for city, lon, lat in (
        ("Dakar", -17.44, 14.69),
        ("Conakry", -13.68, 9.53),  # (the atlas's Conakry, on land: 9.51 is at sea, its coast exact)
        ("Bamako", -8.0, 12.65),
        ("Niamey", 2.11, 13.51),
    ):
        assert "Afrique-Occidentale française" in _holding(then, lon, lat), city
    harbin = _holding(_past_states(1942), 126.63, 45.75)
    assert "Mandchoukouo" in harbin and not any("Chine" in n for n in harbin)


def test_grouped_countries_named_short_on_two_lines_if_need_be():
    """A past year's alliances, their states named (`labels: (countries: true)`): each by the shorter of
    the description's name and the atlas's ("France", not "Troisième République française",
    once stacked with the other long official names over central Europe); a name too long for
    its land on one line on two; none over another; a state the frame cuts (the Russian
    Empire) named on its part within it (equirectangular: on the conic its name's own place lies
    within the frame, named there)."""
    svg = compile_svg(
        '#map(year: 1914, labels: (countries: true), groups: ((legend: "Triple-Entente", countries: ("France",'
        ' "Royaume-Uni", "Empire russe")), (legend: "Triple-Alliance", countries: ("Empire allemand",'
        ' "Autriche-Hongrie", "Italie"))), projection: "equirectangular")',
        past=True,
    )
    labels = _labels(svg)
    assert len(labels) == 6
    assert _apart(labels)
    assert max(w for _, _, w, _ in labels) < 80  # "Royaume-Uni de Grande-Bretagne et d'Irlande": 162
    # (the Russian Empire, framed on its part near the others: named on that part, within the
    # map, not at the frame's edge where its place out of the frame was)
    width = float(re.search(r'width="([\d.]+)pt"', svg).group(1))
    assert all(x + w < width - 20 for x, _, w, _ in labels)


def test_a_past_map_framed_alone_names_its_states_with_a_capital():
    """Europe in 1866 with `labels: (countries: true)` and a frame: no state named (only the countries asked
    were); now those within the frame where their name fits. A past state's name as Wikidata's
    French writes it ("royaume de Saxe") starts with a capital on the map: as written with
    one."""
    assert len(_labels(compile_svg('#map(year: 1866, frame: "Europe", labels: (countries: true))', past=True))) >= 2

    def widths(written: str) -> list[float]:
        svg = compile_svg(f'#set text(lang: "fr")\n#map(year: 1866, countries: ({written}))', past=True)
        return sorted(w for _, _, w, _ in _labels(svg))

    # (written in English: labelled with Wikidata's French, "royaume de Saxe")
    assert widths('"Kingdom of Saxony", "Kingdom of Bavaria"') == widths('"Royaume de Saxe", "Royaume de Bavière"')


@pytest.mark.parametrize(
    ("body", "said"),
    [
        ('#map(countries: ("Basse-Saxe",))', r"Basse-Saxe.* is a region of Allemagne"),
        ('#map(countries: ("France",), regions: ("Bavière",))', r"Bavière.* is a region of Allemagne"),
        ('#map(countries: ("Prusse",))', r"Prusse.* is a state of the past.*1815"),
        # (a state of the map's own year where a state is not taken: said so, not "a year of its time")
        (
            '#map(year: 1914, points: ((at: "Autriche-Hongrie"),))',
            r"Autriche-Hongrie.* is one of the states of 1914, the map's year: in countries",
        ),
        ('#map(year: 1942, countries: ("Pologne",))', r"no state called .Pologne. in 1942.*Reich allemand"),
        ('#map(countries: ("France",), reliefs: ("Guadeloupe",))', r"Guadeloupe.* is a part of France .*in countries"),
        ('#map(cities: ("Groenland",))', r"Groenland.* is a country: in countries"),
    ],
)
def test_a_refusal_says_what_the_atlas_has_instead(body, said):
    """A name the atlas has as something else: the refusal says what (a region and its
    country, a state of a past year or of the map's own, the year's states on a country's land, a country's far
    part), for the next try to be right, never "leave it out" when it can tell."""
    with pytest.raises(Refused, match=said):
        compile_svg(body, past=True)


def test_the_eve_of_the_war_and_germany_one_again():
    """1939 was drawn with 1942's borders, Poland the Reich's, and 1990 with 1985's, Germany still
    two: a layer each. On the 31st of August 1939, Warsaw is Poland's, Danzig neither its nor
    the Reich's, Prague the Reich's; in December 1990, East Berlin Germany's, Riga the Soviet Union's."""

    def holds(year, lon, lat, name):
        states = _past_states(year)
        return any(name in s["n"] for s in states.values() if s["n"] and s["n"][0] in _holding(states, lon, lat))

    assert holds(1939, 21.0, 52.23, "Pologne") and not holds(1942, 21.0, 52.23, "Pologne")
    assert holds(1939, 14.42, 50.09, "Troisième Reich") and holds(1938, 14.42, 50.09, "Tchécoslovaquie")
    assert not holds(1939, 18.65, 54.35, "Pologne") and not holds(1939, 18.65, 54.35, "Troisième Reich")
    assert holds(1990, 13.41, 52.52, "Allemagne") and holds(1990, 13.33, 52.51, "Allemagne")
    assert holds(1990, 24.1, 56.95, "URSS") and holds(1985, 24.1, 56.95, "URSS")


def test_napoleons_empire_and_the_states_of_1850():
    """1812 had no borders at all, and 1850 was drawn with 1815's: Brussels the Netherlands', Athens
    the Ottomans', Santiago Spain's. Napoleon's Empire holds Hamburg, Rome and Amsterdam in 1812, and
    no longer in 1815; Havana is still Spain's captaincy in 1850, never New Spain's."""

    def holder(year, lon, lat):
        states = _past_states(year)
        held = _holding(states, lon, lat)
        return {n for s in states.values() if s["n"] and s["n"][0] in held for n in s["n"]}

    for lon, lat in ((2.35, 48.85), (10.0, 53.5), (12.5, 41.9), (4.9, 52.3)):
        assert "Premier Empire" in holder(1812, lon, lat)
    assert "Premier Empire" not in holder(1815, 10.0, 53.5) and "duché de Varsovie" in holder(1812, 21.0, 52.2)
    assert "Belgique" in holder(1850, 4.4, 50.8) and "Pays-Bas" in holder(1815, 4.4, 50.8)
    assert "Grèce" in holder(1850, 23.7, 38.1) and "Empire ottoman" in holder(1815, 23.7, 38.1)
    assert "Chili" in holder(1850, -70.6, -33.4) and "Mexique" in holder(1850, -99.1, 19.4)
    assert "Captaincy General of Cuba" in holder(1850, -82.0, 22.9)
    assert "Kingdom of Denmark" in holder(1850, 9.5, 56.2)


def test_mexico_and_texas_before_1848():
    """1830 to 1847 were drawn with 1850's borders: California and Texas the United States'. In 1840
    Sacramento's place is Mexico's and Austin the Republic of Texas's; Santa Fe and Laredo, which both
    claimed, no state's (Texas's in OpenHistoricalMap); 1848 on, all four the United States'."""

    def holder(year, lon, lat):
        return set(_holding(_past_states(year), lon, lat)) - {""}

    sacramento, austin, santa_fe, laredo = (-121.5, 38.6), (-97.7, 30.3), (-105.9, 35.7), (-99.4, 27.6)
    assert holder(1840, *sacramento) == {"République centraliste mexicaine"}
    assert holder(1840, *austin) == {"république du Texas"}
    assert holder(1840, *santa_fe) == holder(1840, *laredo) == set()
    assert all(holder(1850, *at) == {"États-Unis"} for at in (sacramento, austin, laredo))


def test_the_punjab_the_sikhs_until_1849():
    """OpenHistoricalMap gives the Punjab to the Company from 1835: taken back from it in 1840
    (FILLS_FILE's `from`), to the Sutlej, the border of the 1809 treaty; the Cape, which it lacks
    from 1814 to 1847, a colony of Britain's."""
    states = _past_states(1840)
    for lon, lat in ((74.3, 31.5), (75.6, 31.33), (71.4, 30.2), (74.8, 34.1)):  # Lahore, Jalandhar, Multan, Srinagar
        assert "Empire sikh" in _holding(states, lon, lat), (lon, lat)
    assert "Empire sikh" not in _holding(states, 76.4, 30.33)  # (Patiala, under the Company)
    (cape,) = [s for s in states.values() if "Cape Colony" in s["n"]]
    assert cape["n"][0] in _holding(states, 19.2, -33.6) and "Royaume-Uni" in " ".join(states[cape["o"]]["n"])
    assert "monarchie de Juillet" in _holding(states, 2.35, 48.85)


@pytest.mark.parametrize("year", [1812, 1815, 1840, 1850, 1866, 1880])
def test_a_land_near_its_ruler_keeps_its_name(year):
    """Taiwan, about as near China as East Prussia is to the Reich, is named: still a land of its own."""
    assert any("Taïwan" in s["n"] and s.get("o") for s in _past_states(year).values())


def test_a_land_over_the_sea_is_not_its_rulers_own():
    """New Guinea's south-east, nearer Australia than East Prussia is to the Reich, isn't Australia itself in 1914."""
    states = _past_states(1914)
    assert "Australie" not in _holding(states, 145.0, -7.5) and "Australie" in _holding(states, 145.0, -25.0)


@pytest.mark.parametrize("year", [1925, 1938, 1939])
def test_east_prussia_is_the_reichs(year):
    """East Prussia, a degree from the rest of the Reich, was taken for a land it ruled, with no
    name: grey on a map of the Reich."""
    states = _past_states(year)
    assert any(
        "Troisième Reich" in s["n"] and s["n"][0] in _holding(states, 20.8, 54.4) for s in states.values() if s["n"]
    )


def test_a_state_is_not_given_anothers_name():
    """OpenHistoricalMap gives Yemen, one from 1990, the United Arab Emirates' Wikidata item: both
    were drawn as the Emirates (ITEM_OF)."""
    states = _past_states(1990)
    for lon, lat, name in ((44.2, 15.4, "Yémen"), (45.0, 13.0, "Yémen"), (54.5, 23.7, "Émirats arabes unis")):
        held = _holding(states, lon, lat)
        assert name in next((s["n"] for s in states.values() if s["n"] and s["n"][0] in held), [])


def test_the_sites_of_history_are_places():
    """The camps of the Shoah are places of history lessons, on a map of 1942 too (Auschwitz
    was refused: no town of its country's largest)."""
    svg = compile_svg(
        '#map(year: 1942, countries: ("Reich allemand",), cities: ("Auschwitz", "Treblinka", "Drancy"))', past=True
    )
    assert svg.startswith("<svg")


def test_a_frame_asked_wins_over_what_is_drawn():
    """The colonial empires of 1914 framed on Africa: the map as tall as Africa, not as wide
    as the world the British Empire spans."""
    size = lambda svg: tuple(float(v) for v in re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', svg).groups())  # noqa: E731
    groups = 'groups: ((legend: "R", empire: "Royaume-Uni"), (legend: "F", empire: "France")), labels: false'
    world = size(compile_svg(f"#map(year: 1914, {groups})", past=True))
    africa = size(compile_svg(f'#map(year: 1914, frame: "Afrique", {groups})', past=True))
    assert world[0] > world[1] * 1.2 and africa[1] > africa[0]
    with pytest.raises(Refused, match=r"no place called .Atlantide. to frame"):
        compile_svg('#map(countries: ("France",), frame: "Atlantide")', past=True)


def test_an_empire_with_a_land_of_no_name():
    """Spain's empire in 1914: one of its lands has no name in the atlas ("array is empty",
    the figure refused); its code then, the map drawn."""
    assert compile_svg('#map(year: 1914, groups: ((legend: "E", empire: "Espagne"),))', past=True).startswith("<svg")


def test_an_empire_holds_its_dominions():
    """The British Empire of 1914 holds its dominions: Australia (a "country" in OpenHistoricalMap,
    no colony_of) was grey on every map of the empires of 1914."""
    states = read_data(atlas_folder(PAST) / "borders" / "1914.cbor")["countries"]
    britain = next(code for code, s in states.items() if "United Kingdom of Great Britain and Ireland" in s["n"])
    for dominion in ("Australia", "Canada", "Dominion of New Zealand"):
        code = next(code for code, s in states.items() if dominion in s["n"])
        assert states[code].get("o") == britain, (dominion, states[code].get("o"))


@pytest.mark.parametrize("year", [1914, 1925, 1942, 1946, 1950, 1960])
@pytest.mark.parametrize("land", ["Canada", "Union sud-africaine", "Australie", "Nouvelle-Zélande"])
def test_a_dominion_leaves_its_empire(year, land):
    """The British Empire of 1960 drew Canada and the Union of South Africa as British:
    OpenHistoricalMap gives them a colony_of until 1982 and 1961. A dominion is its empire's
    until the year it left it (1948), never after, whatever OpenHistoricalMap says; on a map
    of the empire (`empire: "Royaume-Uni"`) as on the state's own ruler."""
    british = year <= 1948
    owner = f'all.at(find-country("{land}", states: () => all, year: {year})).at("o", default: none)'
    ruler = f'find-country("Royaume-Uni", states: () => all, year: {year})'
    expression = f"{{ let all = year-borders({year}, past-borders); {owner} == {ruler} }}"
    assert _past_value(expression) == british
    group = (
        f"{{ let all = year-borders({year}, past-borders); "
        f'read-groups(((legend: "E", empire: "Royaume-Uni"),), states: () => all, year: {year}).at(0).at(0).countries'
        f'.contains(find-country("{land}", states: () => all, year: {year})) }}'
    )
    assert _past_value(group) == british


@pytest.mark.parametrize(
    ("name", "year"),
    [
        ("Union sud-africaine", 1914),
        ("Inde britannique", 1914),
        ("Empire des Indes", 1925),
        ("Nord-Vietnam", 1960),
        ("Terre-Neuve", 1920),
        ("zone soviétique", 1946),  # (Wikidata's « Soviet occupation zone of Germany »)
        ("zone française", 1946),
    ],
)
def test_a_past_state_by_the_name_lessons_give_it(name, year):
    """A state of the past by the name a French lesson writes (« Inde britannique » for the
    British Raj, « Nord-Vietnam »): refused, the map lost the state."""
    body = f'#map(year: {year}, countries: ("{name}",))'
    assert compile_svg(body, past=True).startswith("<svg")


def test_every_layer_of_the_past_has_its_files():
    """history.cbor's years are atlas_past's layers: the tests by year below run on each."""
    years = [year for year, _, _ in read_data(atlas_folder(PAST) / "history.cbor")["years"]]
    assert sorted(years) == sorted(atlas_past.LAYERS)


@pytest.mark.parametrize("year", sorted(atlas_past.LAYERS))
def test_wide_maps_of_the_past_read_coarse_outlines(year):
    """Each past year's coarse outlines in a file of their own (read only by a wide map), fewer
    points than its fine ones."""
    fine = _past_states(year)
    coarse = read_data(atlas_folder(PAST) / "borders" / f"{year}-coarse.cbor")
    count = lambda rings: sum(len(r) for r in rings)  # noqa: E731
    assert sum(count(r) for r in coarse.values()) * 2 < sum(count(fine[c]["r"]) for c in coarse), year


def test_the_history_map_is_the_present_one_given_the_past():
    """notosaurus-atlas-history's map: notosaurus-atlas's, the same drawing for today; a past
    year drawn with the borders of then (the history's files, read by its own functions); the
    present's functions given too."""
    body = '#map(countries: ("France", "Allemagne"), cities: ("Paris",), rivers: ("Rhin",))'
    assert compile_svg(body, past=True) == compile_svg(body)
    assert compile_svg('#map(year: 1914, countries: ("Allemagne",))', past=True) != compile_svg(
        '#map(countries: ("Allemagne",))', past=True
    )
    assert _past_value('fold("Łódź")') == "lodz"


def test_the_two_packages_at_one_version():
    """One version for both packages, the history's lib.typ importing the present's at it
    (tools/atlas.py checks it before a build)."""
    import sys

    sys.path.insert(0, str(ROOT / "tools"))

    atlas_archives.check_packages()
    assert atlas_archives.VERSION == VERSION


def _red_dot(png: bytes) -> tuple[int, int]:
    """Where the map's one red dot is, in pixels (its middle)."""
    image = Image.open(io.BytesIO(png)).convert("RGB")
    red = [(x, y) for x in range(image.width) for y in range(image.height) if image.getpixel((x, y)) == (214, 47, 47)]
    return sum(x for x, _ in red) // len(red), sum(y for _, y in red) // len(red)


def test_a_reservoir_filled_after_the_year_not_drawn_its_river_instead():
    """The Dnieper in 1914 with Kremenchuk's (1959) and Kakhovka's (1956) reservoirs, drawn as
    every year's lakes: a past map draws a reservoir only from its year on, the river's course
    through it before (never a hole)."""

    def drawn(year: int) -> tuple[int, float]:
        svg = compile_svg(
            f'#map(year: {year}, rivers: ("Dniepr",), cities: ("Kiev", "Odessa"), labels: false)', past=True
        )
        lakes = len(re.findall(r'<path fill="#b5d2ec"', svg))
        river = re.findall(r'<path fill="none" stroke="#3b7dc4" stroke-width="1.1"[^>]*d="([^"]*)"', svg)
        return lakes, sum(len(d) for d in river)

    (before, course_before), (after, course_after) = drawn(1914), drawn(1985)
    assert after >= before + 2
    assert course_before > course_after  # (its course through them drawn in 1914)


def test_a_land_no_state_holds_is_drawn_as_land():
    """Africa in 1900: Liberia and Barotziland grey as the other states not asked; the Gold
    Coast's inland, which the year's sources leave to no state, grey too (today's land under
    the states), not the sea's colour it had (a hole in Africa)."""
    body = '#map(year: 1900, frame: "Africa", labels: false'
    plain = Image.open(io.BytesIO(to_png(compile_svg(body + ")", past=True)))).convert("RGB")
    for name, at in {
        "Monrovia": (6.5, -9.8),
        "Mongu": (-15.25, 23.13),
        "Kumasi": (6.69, -1.62),
        "Tamale": (9.4, -0.85),
    }.items():
        x, y = _red_dot(to_png(compile_svg(body + f', points: ((name: "{name}", at: {at}),))', past=True)))
        assert plain.getpixel((x, y)) == (228, 228, 228), name


@pytest.mark.parametrize("year", sorted(atlas_past.LAYERS))
def test_no_state_white_unless_asked(year):
    """Every layer's states: white only when asked (countries), every other grey."""
    for frame in ("Africa", "Europe"):
        svg = compile_svg(f'#map(year: {year}, frame: "{frame}", labels: false)', past=True)
        assert svg.count('fill="#ffffff"') == 1, frame  # (the page's, under the map)
    shown = compile_svg(f'#map(year: {year}, countries: ("France",), labels: false)', past=True)
    assert shown.count('fill="#ffffff"') > 1


def test_a_state_of_approximate_borders_drawn_dashed_and_said():
    """A state OpenHistoricalMap lacks, made of today's divisions (tools/atlas-past-fills.json:
    the Ethiopian Empire of Tigray and Amhara): its borders are those divisions', not its own;
    the data marks it ("a"), the map dashes its outline and its legend says « frontière
    approximative ». A state of exact borders (OHM's, or the occupation zones that followed
    the Länder) is drawn whole, no such legend."""
    ethiopia = [c for c in _past_states(1880).values() if "Ethiopian Empire" in c["n"]]
    assert ethiopia and ethiopia[0].get("a") == 1
    # (its approximate part only, "l": its borders with the land left to none, not its coast: the
    # Kingdom of Hejaz's along the Red Sea drawn whole)
    hejaz = next(c for c in _past_states(1925).values() if "Kingdom of Hejaz" in c["n"])
    dashed_length = sum(_length(line) for line in hejaz["l"])
    assert 0 < dashed_length < 0.75 * sum(_length(ring) for ring in hejaz["r"])  # (its coast, a third, whole)
    zones = [c for c in _past_states(1946).values() if any("occupation zone" in n for n in c["n"])]
    assert len(zones) == 4 and all("a" not in c for c in zones)

    dashed = compile_svg('#map(year: 1880, countries: ("Ethiopian Empire",))', past=True)
    whole = compile_svg('#map(year: 1880, countries: ("Empire allemand",))', past=True)
    assert "stroke-dasharray" in dashed and "stroke-dasharray" not in whole
    # (a legend under the map: the figure taller than its frame; none without)
    assert _below_frame(dashed) > _below_frame(whole) + 8


def _below_frame(svg: str) -> float:
    """How far the figure reaches below the map's frame (its legend, the page's margins), in points."""
    height = float(re.search(r'height="([\d.]+)pt"', svg).group(1))
    frame = float(re.search(r'fill="#e8f1f8"[^>]*d="M 0 0v ([\d.]+)h', svg).group(1))
    return height - frame


def _length(points: list) -> float:
    """A line's or a ring's length, in the atlas's units."""
    return sum(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 for (x0, y0), (x1, y1) in itertools.pairwise(points))


@pytest.mark.parametrize("year", sorted(atlas_past.LAYERS))
def test_a_past_states_coast_is_todays_not_its_waters(year):
    """OpenHistoricalMap's states reach into the sea (their waters); they were cut to the land
    and a margin of 0.1° around it (to find what each holds), never to the land itself:
    Corsica's and Sardinia's coasts, 11 km out each, joined across the Strait of Bonifacio
    (11 km) on every past map. Each state now cut to today's land: the two islands apart."""
    import shapely

    strait = shapely.box(7.5, 38.5, 10.5, 43.5)
    lands = [land(s["r"]) for s in _past_states(year).values()]
    corsica = next(g for g in lands if g.contains(shapely.Point(9.15, 42.2)))
    sardinia = next(g for g in lands if g.contains(shapely.Point(9.0, 40.0)))
    assert corsica.intersection(strait).distance(sardinia.intersection(strait)) > 0.05, year


def test_two_past_states_share_their_border_on_the_same_points():
    """A year's states were simplified each alone: France's and Italy's border in 1914, cut to
    today's coast, drawn as two lines a little apart where it meets the sea (Menton). The
    year's states simplified together now: France's points along its border with Italy are
    Italy's."""
    import shapely

    states = read_data(atlas_folder(PAST) / "borders" / "1914.cbor")["countries"]

    def named(name):
        return next(s for s in states.values() if name in s["n"])

    france, italy = named("French Third Republic"), named("Kingdom of Italy")
    italy_points = {(x, y) for r in italy["r"] for x, y in r}
    italy_outline = land(italy["r"]).boundary
    # (France's points on Italy's outline: on its border, not its coast nearby)
    on_border = [
        (x, y) for r in france["r"] for x, y in r if italy_outline.distance(shapely.Point(x / 100, y / 100)) < 0.005
    ]
    assert len(on_border) > 10
    shared = sum(1 for q in on_border if q in italy_points)
    assert shared / len(on_border) > 0.95, (shared, len(on_border))


def _land_of(states: dict):
    """The land of these (their rings, joined), in degrees."""
    import shapely

    return shapely.union_all(
        [
            shapely.make_valid(shapely.Polygon([(x / 100, y / 100) for x, y in r]))
            for s in states.values()
            for r in s["r"]
        ]
    )


@functools.cache
def _todays_land():
    """Today's land without its lakes, in degrees (the exclaves' test's, made once a process)."""
    today = read_data(atlas_folder() / "atlas.cbor")
    return _land_of(today["countries"]).difference(_land_of(dict(enumerate(today["lakes"]))))


def test_schwarzburg_rudolstadt_keeps_frankenhausen():
    """A part of a state smaller than SMALLEST was left out as a small island is, though it lay
    on land, its border with the states around it: Schwarzburg-Rudolstadt's Frankenhausen in
    1815 drawn as no one's land, its state without it."""
    import shapely

    (rudolstadt,) = [s for s in _past_states(1815).values() if "principauté de Schwarzbourg-Rudolstadt" in s["n"]]
    assert _land_of({"r": rudolstadt}).contains(shapely.Point(11.10, 51.36))  # (Frankenhausen)


@pytest.mark.parametrize("year", sorted(atlas_past.LAYERS))
def test_a_past_states_exclave_is_kept_not_left_to_none(year):
    """A part of a state smaller than SMALLEST was left out as a small island is, though it lay
    on land, its border with the states around it (Frankenhausen, above); Liechtenstein, a part
    of the land OHM leaves to none, too (that land, across the whole world, its European parts
    moved by 360° as a place framed across the 180th meridian is). A small part sharing a border
    is kept, the land no one holds where it is: no land within a year's states is left out of
    them (but its lakes; a strip between two states' borders OHM draws apart, thin, is another
    matter)."""
    import shapely

    land = _todays_land()
    then = _land_of(_past_states(year))
    # (Koh Kong's estuary, 3 km of water between Siam's bank and Vietnam's in 1840, closed at its
    # mouth by their outlines: today's land, simplified, has no water there)
    koh_kong = shapely.Point(102.97, 11.63).buffer(0.05)
    holes = [
        shapely.Polygon(hole)
        for g in getattr(then, "geoms", [then])
        if g.geom_type == "Polygon"
        for hole in g.interiors
    ]
    # (an exclave's hole: as large as a small state, compact, not a strip (4πA/P², a disc's
    # 1: an estuary between two banks some 0.1), on land)
    left = [
        h
        for h in holes
        if 0.002 <= h.area < 0.02
        and 4 * math.pi * h.area / h.length**2 >= 0.2
        and h.intersection(land).area >= 0.9 * h.area
        and not h.intersects(koh_kong)
    ]
    assert not left, (year, [tuple(round(c, 2) for c in h.representative_point().coords[0]) for h in left])


def test_a_tiny_part_of_a_state_inside_its_neighbour_is_kept():
    """A part of a state smaller than SMALLEST, within a neighbour, borders it all round: kept
    (#78). Its neighbours were joined, all of them, to test it: the union of every state near
    Belgium filled the hole Baarle-Hertog makes in the Netherlands, the enclave then bordering
    none, dropped in 1972. Each neighbour's border now tested alone, around the part: Belgium
    holds Baarle-Hertog in every year it is a state."""
    layers = sorted(atlas_folder(PAST).glob("borders/[0-9][0-9][0-9][0-9].cbor"))
    years = [int(layer.stem) for layer in layers]
    belgian = [y for y in years if any("Belgium" in s["n"] for s in _past_states(y).values())]
    assert len(belgian) >= 10, belgian  # (from 1866 at least: a glob or a name gone finds none)
    for year in belgian:
        states = _past_states(year)
        belgium = next(s["n"][0] for s in states.values() if "Belgium" in s["n"])
        assert belgium in _holding(states, 4.935, 51.435), year  # (Baarle-Hertog)


def test_a_ring_the_same_in_several_years_stored_once():
    """A state's outline unchanged from one layer to the next was stored again in each (24,977
    rings in the 20 layers, 4,469 distinct): each ring now once in its period's table, a layer
    giving its index (fine and coarse alike); a period cut where its table would outgrow
    RING_TABLE times its largest layer (a map of one year reads its period's table whole)."""
    a, b, c = [1, 2, 3, 4], [5, 6, 7, 8], [9, 9, 9, 9]
    layers = {
        1914: {"year": 1914, "countries": {"X": {"n": ["X"], "r": [a, b], "ln": [0]}, "Y": {"n": ["Y"]}}},
        1925: {"year": 1925, "countries": {"X": {"n": ["X"], "r": [b, c]}}},
    }
    files = atlas_archives.shared_rings(layers)
    table = files["borders/rings-1914.cbor"]
    assert arced(table["arcs"], [{"r": table["rings"]}])[0]["r"] == [atlas_archives.undelta(r) for r in (a, b, c)]
    assert files["borders/1914.cbor"] == {
        "rings": "rings-1914",
        "year": 1914,
        "countries": {"X": {"n": ["X"], "r": [0, 1], "ln": [0]}, "Y": {"n": ["Y"]}},
    }
    assert files["borders/1925.cbor"]["countries"]["X"]["r"] == [1, 2]
    coarse = atlas_archives.shared_rings({1914: {"X": [a]}, 1925: {"X": [a], "Z": [c]}}, "-coarse")
    assert coarse == {
        "borders/1914-coarse.cbor": {"rings": "rings-1914-coarse", "countries": {"X": [0]}},
        "borders/1925-coarse.cbor": {"rings": "rings-1914-coarse", "countries": {"X": [0], "Z": [1]}},
        "borders/rings-1914-coarse.cbor": [a, c],
    }
    # (years sharing no ring: a period of RING_TABLE layers at most; sharing them: one period)
    years = list(range(1900, 1901 + atlas_archives.RING_TABLE))
    many = {year: [[year, k, 0, 0] for k in range(10)] for year in years}
    assert atlas_archives.periods(many) == [years[:-1], years[-1:]]
    assert atlas_archives.periods({1900: [a, b], 1914: [a, b], 1925: [a, c]}) == [[1900, 1914, 1925]]


def test_the_layers_outlines_in_two_tables():
    """Five periods stored a coast that never moved five times (the archive 2.90 MB, 2.42 in two):
    the layers' rings in two tables, the coarse ones too, each year's file naming its own."""
    folder = atlas_folder(PAST) / "borders"
    for kind in ("", "-coarse"):
        tables = {p.stem for p in folder.glob("rings-*.cbor") if p.stem.endswith("-coarse") == bool(kind)}
        named = {cbor2.loads((folder / f"{year}{kind}.cbor").read_bytes())["rings"] for year in atlas_past.LAYERS}
        assert named == tables and len(tables) == 2, tables


def test_the_history_gives_the_present_each_layer_as_it_was():
    """The present's map reads the past only through the history's `layer` and `coarse`: each
    gives a year's states, and its coarse outlines, as the file of that year once held them,
    every ring in its place (the table read back: a state's rings as their arcs, the table's
    "arcs" with them, which the present's map reads back), nothing else (no "rings")."""
    folder = atlas_folder(PAST)
    tables = sorted(p.name for p in folder.glob("borders/rings-*.cbor"))
    assert tables and len(tables) < len(list(folder.glob("borders/[0-9][0-9][0-9][0-9].cbor")))
    for year in (1812, 1815, 1840, 1850, 1914, 1939, 1985, 1990):
        layer, coarse = _past_value(f"((past-borders.layer)({year}), (past-borders.coarse)({year}))")
        stored = cbor2.loads((folder / "borders" / f"{year}.cbor").read_bytes())
        assert list(layer) == ["year", "countries", "arcs"] and layer["year"] == year
        table = cbor2.loads((folder / "borders" / f"{stored['rings']}.cbor").read_bytes())
        assert layer["arcs"] == table["arcs"]
        for code, state in stored["countries"].items():
            assert layer["countries"][code] == state | {"r": [table["rings"][i] for i in state["r"]]}, (year, code)
        stored = cbor2.loads((folder / "borders" / f"{year}-coarse.cbor").read_bytes())
        rings = cbor2.loads((folder / "borders" / f"{stored['rings']}.cbor").read_bytes())
        assert coarse == {code: [rings[i] for i in indices] for code, indices in stored["countries"].items()}


def test_the_present_reads_a_layers_rings_back_from_their_arcs():
    """A past year's states as the present's map draws them (year-borders: their rings rebuilt
    from the period's arcs by the geometry plugin, each by delta) are the points the build gave
    them (read back in Python, `read_data`), each ring from its first point, the same way round;
    a state's lines ("l": the part of its outline its fills make) by delta, as stored."""
    folder = atlas_folder(PAST)
    for year in (1815, 1914, 1972):
        drawn = unpacked(_past_value(f"year-borders({year}, past-borders)"))
        assert drawn == read_data(folder / "borders" / f"{year}.cbor")["countries"], year
        stored = cbor2.loads((folder / "borders" / f"{year}.cbor").read_bytes())["countries"]
        lines = {code: s["l"] for code, s in stored.items() if "l" in s}
        assert lines or year != 1815
        assert {code: drawn[code]["l"] for code in lines} == {
            code: [atlas_archives.undelta(line) for line in ls] for code, ls in lines.items()
        }


def test_west_berlin_drawn_over_east_germany_whatever_the_groups_order():
    """In 1989, West Berlin is West Germany's ring lying in East Germany (whose outer ring holds no
    hole). Each ring drawn the largest first, West Germany's group first or not, Berlin's zoom
    inset shows it in West Germany's colour; East Germany, drawn after, covered it."""
    body = (
        '#map(year: 1989, groups: ((legend: "W", countries: "West Germany"), (legend: "E", countries: '
        '"East Germany")), cities: ("Berlin", "Potsdam"), zoom: "Berlin", labels: false)'
    )
    image = Image.open(io.BytesIO(to_png(compile_svg(body, past=True)))).convert("RGB")
    west, map_colours = (239, 193, 89), ((232, 241, 248), (228, 228, 228))  # (its group's tint; sea, land)
    # (under the map's frame, its last row with sea or grey land: the legend, then the inset)
    below = max(
        y for y in range(image.height) if any(image.getpixel((x, y)) in map_colours for x in range(0, image.width, 4))
    )
    seen = sum(1 for y in range(below, image.height) for x in range(image.width) if image.getpixel((x, y)) == west)
    assert seen > 5000  # (the legend's swatch alone some 1,400)


@pytest.mark.parametrize(
    "body",
    [
        'map(year: 1989, countries: "West Germany", cities: ("Berlin", "Potsdam"), zoom: "Berlin")',
        'map(year: 1989, countries: "West Germany", cities: ("Berlin", "Potsdam"), zoom: "Berlin", elevation: true)',
        'map(year: 1914, countries: "France", cities: ("Paris", "Versailles", "Saint-Denis", "Lyon"), zoom: "Paris")',
        'map(year: 1815, countries: "France", cities: ("Paris", "Versailles", "Saint-Denis", "Lyon"), zoom: auto)',
    ],
)
def test_a_past_maps_zoom_inset_around_a_state_shown(body):
    """A zoom inset's ground draws its countries' first-level divisions, today's countries' alone:
    a past year's states have none (its map draws no regions), its inset none either, never a
    regions file read for a past state."""
    assert compile_svg("#" + body, past=True)
