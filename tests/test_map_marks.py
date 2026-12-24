"""notosaurus-atlas: what a map marks: cities (the largest, each once), circles by value,
points, lines and icons, the scale bar, the parallels, the locator, the north arrow, a legend's
numbers (atlas_typst: how a map is drawn here)."""

import io
import itertools
import re

import pytest
from atlas_typst import Refused, atlas_folder, compile_svg, internals, read_data, to_png
from map_helpers import _atlas_folder, _dashed_length, _labels, _left_out, _size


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


def test_a_line_through_cities_by_their_names():
    """A line's points by the atlas's cities, mixed with coordinates: drawn as by the cities' own
    coordinates, no city marked by it."""
    paris, lyon = _city_degrees("Paris"), _city_degrees("Lyon")
    line = '#map(countries: "France", lines: ((name: "L", '
    by_name = compile_svg(line + 'style: "rail", through: ("Paris", (46, 4), "Lyon")),))')
    by_point = compile_svg(line + f'style: "rail", through: ({paris}, (46, 4), {lyon})),))')
    assert by_name == by_point


def test_a_lines_own_colour():
    """`color`: the line and its legend's sample in it, as a route's shade; its style's else."""
    asked = '#map(countries: "France", lines: ((name: "L", through: ("Paris", "Lyon"), style: "wall"{}),))'
    plain, green, british = (compile_svg(asked.format(c)) for c in ("", ', color: "green"', ', colour: "green"'))
    assert plain.count("#5b3a1e") == 2 and "#5b3a1e" not in green
    assert green == british


def _between(asked: str, past: bool = False) -> list[list[tuple[float, float]]]:
    """The runs of the border a line `between` places follows, as read (in degrees)."""
    year, borders = ("1985", "past-borders + (year: 1985)") if past else ("none", "none")
    runs = internals(
        f"#let states = year-borders({year}, {borders})\n"
        f"#let m = (past: {str(past).lower()}, year: {year}, about: (), among: (), lenient: false,"
        f" states: () => states, borders: () => {borders})\n"
        f'#metadata(read-lines(m, ((name: "L", between: {asked}),)).at(0).map(l => l.at)) <found>\n',
        past=past,
    )
    return [[(x / 100, y / 100) for x, y in run] for run in runs]


def test_a_line_between_two_countries_follows_the_border_they_share():
    """The two Koreas' border: one run, from the Yellow Sea to the Sea of Japan, the same whichever
    side is said first; no piece of either's coast."""
    (run,) = _between('("North Korea", "South Korea")')
    (back,) = _between('("South Korea", "North Korea")')
    assert set(run) == set(back)
    (west, _), (east, _) = sorted((run[0], run[-1]))
    assert 126 < west < 127 and 128 < east < 129
    assert all(37.5 < y < 38.8 for _, y in run)


def test_a_line_between_several_states_of_the_past_is_one_run():
    """The Iron Curtain in 1985, two states on one side, three on the other: one line from the
    Baltic to Austria's south-east, joined where three states meet and over the corners one of the
    two states draws otherwise."""
    runs = _between('(("West Germany", "Austria"), ("East Germany", "Czechoslovakia", "Hungary"))', past=True)
    assert len(runs) == 1
    south, north = sorted((runs[0][0], runs[0][-1]), key=lambda q: q[1])
    # (no stride across country: a gap drawn over is a corner's)
    assert max(max(abs(a[0] - b[0]), abs(a[1] - b[1])) for a, b in itertools.pairwise(runs[0])) < 0.5
    assert 53.7 < north[1] < 54.2 and 10.5 < north[0] < 11.2
    assert 46.5 < south[1] < 47.2 and 15.8 < south[0] < 16.6


def test_a_dashed_line_on_a_border_over_white():
    """A dashed line between two countries shown: a white line under it, their outlines not seen
    through its gaps; none under a plain one."""
    asked = '#map(countries: ("France", "Spain"), lines: ((style: "{}", between: ("France", "Spain")),))'
    white = [
        len(re.findall(r'stroke="#ffffff"[^>]*stroke-width="2"', compile_svg(asked.format(s))))
        for s in ("border", "wall")
    ]
    assert white == [2, 0]  # (each side of Andorra)


def test_a_line_between_places_a_region_or_a_country_of_one_name():
    """Georgia and Florida, the United States shown: its states, not the country; the country when
    the map shows it."""
    line = 'lines: ((name: "L", between: ("Georgia", "{}")),)'
    assert "<svg" in compile_svg(f'#map(countries: "United States", {line.format("Florida")})')
    assert "<svg" in compile_svg(f'#map(countries: "Georgia", {line.format("Armenia")})')


def test_a_line_between_regions_on_a_past_map_refused_as_a_region():
    """A region on one side of a line, on a map of a past year: refused as regions are elsewhere,
    no state of then offered in its place; a country of today, the states then on its land."""
    asked = '#map(year: 1985, countries: "France", lines: ((name: "L", between: ("{}", "{}")),))'
    with pytest.raises(Refused, match=r"no regions on a map of a past year") as refused:
        compile_svg(asked.format("Bretagne", "Normandie"), past=True)
    assert "maybe" not in str(refused.value)
    with pytest.raises(Refused, match=r"its land was then"):
        compile_svg(asked.format("France", "Germany"), past=True)


def test_a_line_a_lenient_map_cant_draw_left_out():
    """Lenient: a line between places sharing no border, or through one city found, left out, said."""
    body = (
        '#map(countries: "France", lenient: true, lines: ((name: "A", between: ("France", "Poland")),'
        ' (name: "B", through: ("Paris", "Atlantis"))))'
    )
    left = _left_out(body)[0]
    assert [(x["kind"], x["name"]) for x in left] == [("line", "A"), ("city", "Atlantis"), ("line", "B")]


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
        ('lines: ((name: "L", between: "France"),)', r"two sides"),
        ('lines: ((name: "L", between: ("France", "Poland")),)', r"share no border"),
        ('lines: ((name: "L", between: ("Bretagne", "France")),)', r"share no border"),
        ('lines: ((name: "L", between: ("Loire-Atlantique", "Pays de la Loire")),)', r"share no border"),
        ('lines: ((name: "L", between: ("Réunion", "France")),)', r"share no border"),
        ('lines: ((name: "L", between: ("France", "Spain"), through: ("Paris", "Lyon")),)', r"one of them"),
        ('lines: ((name: "L", through: ("Paris", "Atlantis")),)', r"no city called .Atlantis."),
        ('lines: ((name: "L", through: ("Paris", "Lyon"), color: "mauve"),)', r"color is one of the map's"),
        ("points: 3", r"a point is \(at: .*; or a list of them, not 3"),
        ("lines: 3", r"a line is \(name: .*; or a list of them, not 3"),
        ("cities: 3", r"cities is a name, a list of them, or \(name: .…., label: false\), not 3"),
        ("rivers: 3", r"rivers is a name, a list of them, or \(name: .…., label: false\), not 3"),
    ],
)
def test_coordinates_wrongly_written_said(asked, said):
    """What the map can't draw by coordinates stops the figure, saying why; a place the atlas
    lacks asked by its name is still refused as before (its coordinates are only for it)."""
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: ("France",), {asked})')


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


def test_a_point_at_a_country_is_its_icon_where_the_map_names_it():
    """A country's flag, a symbol on a country: a point's `at` was a city or coordinates only
    ("France" refused: a country). A country, by any of its names or codes, is a point there:
    its icon where the atlas writes its name, the same as by that point's coordinates. A city
    of the name comes first (Luxembourg the city); a country's point is its icon, never a name
    nor a dot alone."""
    countries = read_data(atlas_folder() / "atlas.cbor")["countries"]
    x, y = countries["FRA"]["at"]
    by_point = compile_svg(f'#map(countries: "France", points: ((at: ({y / 100}, {x / 100}), icon: "harbor"),))')
    for at in ("France", "FR", "FRA", "Frankreich"):
        assert compile_svg(f'#map(countries: "France", points: ((at: "{at}", icon: "harbor"),))') == by_point, at
    lx, ly = countries["LUX"]["at"]
    city = compile_svg('#map(countries: "Luxembourg", points: ((at: "Luxembourg", icon: "harbor"),))')
    country = f'#map(countries: "Luxembourg", points: ((at: ({ly / 100}, {lx / 100}), icon: "harbor"),))'
    assert city != compile_svg(country)
    for point in ('(at: "France")', '(at: "France", icon: "harbor", name: "France")'):
        with pytest.raises(Refused, match=re.escape('a point at a country ("France") is its icon')):
            compile_svg(f'#map(countries: "France", points: ({point},))')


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
        # (the groups' and zones' countries read for them, written wrong: refused with their
        # form, never "type string has no method map")
        ('groups: "Spain", cities: (largest: 5)', r'a group is \(legend.*; or a list of them, not "Spain"'),
        ('groups: ("Spain",), cities: (largest: 5)', r"a group is \(legend"),
        ('zones: ((legend: "Z", countries: 3),), cities: (largest: 5)', r"a zone is \(legend.*; countries not 3"),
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


def test_detail_the_least_distance_between_two_points_of_an_outline():
    """An outline drawn at 1:10m kept a point for each point of the page: a map of Canada,
    its thousands of islands and lakes, past what Notosaurus takes in a figure (200 KB). `detail`
    is that distance (1pt by default): larger, a lighter map; and a lake or a land around smaller
    than a point across is never drawn (unseen: a map of the United States drew 222 lakes,
    most of them Canada's, at a point or less)."""
    usa = '#map(countries: ("United States of America",){})'
    fine, light = compile_svg(usa.format("")), compile_svg(usa.format(", detail: 2pt"))
    assert len(light) < 0.7 * len(fine)
    assert fine.count('fill="#e8f1f8" fill-rule="nonzero" stroke="#a0a0a0"') < 180
    for wrong in ("0pt", "2", "1em", '"fine"'):
        with pytest.raises(Refused, match="detail is a length"):
            compile_svg(usa.format(f", detail: {wrong}"))


def test_points_of_ones_own_never_joined_as_a_towns_suburbs():
    """zoom: auto joins towns too close to tell apart into one agglomeration (one dot, their
    names after it); points of one's own (sites, finds), with no population to choose a main
    one, each stay their own mark: two sites 3 km apart were one dot."""
    sites = '(at: (45.0, 3.0), name: "Alpha"), (at: (45.02, 3.03), name: "Beta")'
    body = '#map(countries: "France", points: (' + sites + "), zoom: {})"
    assert (
        compile_svg(body.format("auto")).count('fill="#d62f2f"')
        == compile_svg(body.format("false")).count('fill="#d62f2f"')
        == 2
    )


def test_a_zoom_inset_never_hides_a_zone_or_a_line():
    """A zoom inset goes in a corner of the map only where it hides none of what the map was
    asked besides its land: a zone (by shape, around, countries, regions, places), a line, a
    river (a point of it there), a water or a relief (half of it); else under the map. It hid a
    zone of one's own in Japan's top left corner whole, its legend naming nothing seen."""
    import json

    def height(svg: str) -> float:
        return float(re.search(r'<svg[^>]*height="([\d.]+)', svg).group(1))

    cities = 'countries: "Japan", cities: ("Tokyo", "Yokohama", "Kawasaki", "Osaka", "Sapporo")'
    square = {"type": "Polygon", "coordinates": [[[131, 40.5], [135, 40.5], [135, 42.5], [131, 42.5], [131, 40.5]]]}
    shape = "json(bytes(" + json.dumps(json.dumps(square)) + "))"
    zone = compile_svg(f'#map({cities}, zones: ((legend: "Z", shape: {shape}),))')
    line = compile_svg(f'#map({cities}, lines: ((name: "L", through: ((43, 132), (41, 136))),))')
    # (in its corner, the inset adds the legend's height only; under the map, its own too)
    alone = compile_svg(f'#map({cities}, zones: ((legend: "Z", around: ((31, 129), (31, 130), (32, 130))),))')
    assert height(zone) > height(alone) + 50 and height(line) > height(alone) + 50
