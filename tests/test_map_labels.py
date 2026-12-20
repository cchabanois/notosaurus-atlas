"""notosaurus-atlas: the names a map writes: placed on their land or beside it, apart, never
cut by the frame, in the page's language, with a halo; names left unwritten, places marked by
numbers (atlas_typst: how a map is drawn here)."""

import re

import pytest
from atlas_typst import ROOT, Refused, atlas_folder, compile_svg, internals, read_data
from map_helpers import _apart, _labels, _letters, _marks, _placed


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


def test_a_part_of_the_world_shown_names_each_of_its_countries():
    """A part of the world in countries (the Maghreb) with another country: each of its
    countries named by its own name, as when listed one by one (the names were paired with
    the countries in order, "Maghreb" written on Morocco and "France" on Algeria)."""
    svg = lambda countries: compile_svg(f"#map(countries: ({countries}), labels: (countries: true))")  # noqa: E731
    assert svg('"Maghreb", "France"') == svg('"Maroc", "Algérie", "Tunisie", "France"')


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
        "  let item = atlas().countries.at(c)\n"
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
    # (their letters too: « Appalaches »'s p was on « Mississippi », their boxes side by side)
    assert _apart(_letters(svg))


WORLD_RELIEFS = (
    '#set text(lang: "fr")\n#map(reliefs: ("Everest", "Kilimandjaro", "Aconcagua", "Fuji", "Mauna Loa",'
    ' "Piton de la Fournaise", "Amazonie", "Grand Rift"), projection: "equirectangular")'
)


def test_a_names_letters_never_on_another_names():
    """The world's reliefs a lesson names (peaks, volcanoes, the Amazon, the Great Rift):
    « Kilimandjaro » was written on « Grand Rift », their boxes (from the capitals' top to the
    baseline) side by side, its j on the G. Every name's letters, its accents and descenders
    too, kept off the others'."""
    letters = _letters(compile_svg(WORLD_RELIEFS))
    assert len(letters) == 8
    assert _apart(letters)


def test_a_name_always_written_placed_before_those_that_may_yield():
    """A relief's area's name (the Great Rift's) placed first took the spot beside
    Kilimanjaro's ▲, whose name, always written, was then sent off with a line to it. The names
    that may be left out (a relief's, a river's, a sea's area) are placed after the others: no
    peak's name stands off its ▲."""
    svg = compile_svg(WORLD_RELIEFS)
    peaks = [(x, y) for x, y, r in _marks(svg) if r == 4]
    assert len(peaks) == 6
    # (a line to a name placed further: from its place)
    leads = [(e, f) for element, (*_, e, f) in _placed(svg) if element.get("stroke") == "#5a5a5a"]
    assert leads and not any(abs(x - e) < 0.5 and abs(y - f) < 0.5 for x, y in peaks for e, f in leads)


def test_a_name_has_a_halo_not_a_pale_box():
    """A name was laid on a white box at 70 %: on a coloured region, a pale rectangle round it
    (Normandy's orange under its name). Its letters now drawn first in white, 1 pt thick, then
    in their colour over them: no box seen, the name still legible over a border."""
    svg = compile_svg('#map(countries: "France", regions: ("Normandie", "Bretagne"), cities: "Paris")')
    assert "#ffffffb2" not in svg
    assert re.search(r'<use [^>]*stroke="#ffffff" stroke-width="1" stroke-linecap="round" stroke-linejoin="round"', svg)
    assert len(_labels(svg)) >= 3  # (the names' places: Paris, Normandie, Bretagne)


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


def test_no_text_on_a_map_smaller_than_7pt():
    """The parallels' names were 6.5pt, every other text of the map 7pt or more: a map with
    parallels fitted to a phone (Notosaurus's cards) read at 6.5px, too small. Every size the
    packages give a text is 7pt or more."""
    sizes = {
        (path.name, float(size))
        for package in ("notosaurus-atlas", "notosaurus-atlas-history")
        for path in (ROOT / "packages" / package).glob("*.typ")
        for size in re.findall(r"text\((\d+(?:\.\d+)?)pt", path.read_text(encoding="utf-8"))
    }
    assert sizes and all(size >= 7 for _, size in sizes), sorted(s for s in sizes if s[1] < 7)
