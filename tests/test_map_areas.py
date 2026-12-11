"""notosaurus-atlas: areas coloured: groups, zones (of regions, around places, of one's own
shape), shades by value, their colours asked by name, hatched for a page in grey, their legend
(atlas_typst: how a map is drawn here)."""

import re

import pytest
from atlas_typst import Refused, compile_svg
from map_helpers import _colours, _dashed_length, _fills


def test_a_region_too_small_to_see_is_circled():
    """Rhode Island, or Hawaii's islands beside the whole United States: a circle around it
    (its colour alone wouldn't show); Texas, seen, has none."""
    for state, circled in (("Rhode Island", True), ("Hawaï", True), ("Texas", False)):
        svg = compile_svg(f'#map(countries: ("USA",), regions: ("{state}",), labels: false)')
        assert ("#d9822b" in svg) == circled, state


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
        ('((legend: "A", countries: ("France",), fill: red),)', r"not .fill."),
        ("(" + '(legend: "A", countries: ("France",)),' * 11 + ")", r"at most 10 groups"),
    ],
)
def test_a_group_wrongly_written_said(groups, said):
    """A group the map can't draw stops the figure, saying why, for the AI to write it again;
    never guessed."""
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map(groups: {groups})")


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
        ('((legend: "Z", regions: ("Meuse",), colour: red),)', r"color is one of the map's 10, .orange., .blue."),
        ('((legend: "Z", regions: ("Meuse",), colour: "turquoise"),)', r"not .turquoise."),
        ('((legend: "Z", regions: ("Atlantis",)),)', r"no region called .Atlantis."),
    ],
)
def test_a_zone_wrongly_written_said(zones, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: ("France",), zones: {zones})')


def test_groups_and_zones_hatched_for_a_page_in_grey():
    """`print: "bw"`: each group and zone a black pattern in place of its colour (a page
    printed in black and white), the legend's samples too; no group's colour left. A print
    other than "color" or "bw" said."""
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
    with pytest.raises(Refused, match=r'print is "color" \(or "colour"\) or "bw"'):
        compile_svg('#map(countries: ("France",), print: "grey")')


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
            'groups: ((legend: "A", countries: "France", colour: "turquoise"),)',
            r"the group .A..s color is one of the map's 10",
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
            r"the flows of .T. are .red. and .blue.: a kind of flow is one color",
        ),
        (
            'flows: ((from: "Maroc", to: "France", legend: "T", colour: rgb("#f00")),)',
            r"a flow of .T..s color is one of the map's 10",
        ),
    ],
)
def test_a_colour_not_the_palettes_or_asked_twice_said(asked, said):
    """A colour the palette doesn't name (a name always read on its colours, every one told
    apart by those who see colours differently), or one colour for two marks drawn together:
    refused, said."""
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


def test_shades_up_to_nine_classes_six_in_black_and_white():
    """Nine classes at most in colour, each its own shade; six in black and white, where greys
    further apart are not told apart: more refused, said."""
    values = ", ".join(
        f'"{c}": {i}'
        for i, c in enumerate(
            (
                "France",
                "Spain",
                "Portugal",
                "Italy",
                "Germany",
                "Belgium",
                "Netherlands",
                "Austria",
                "Switzerland",
                "Poland",
            )
        )
    )
    plain = set(_fills(compile_svg('#map(countries: ("France", "Poland"), labels: false)')))
    nine = compile_svg(f'#map(shades: (values: ({values}), unit: "u", classes: 9), labels: false)')
    assert len(set(_fills(nine)) - plain) == 9
    assert compile_svg(f'#map(shades: (values: ({values}), unit: "u", classes: 6), print: "bw", labels: false)')
    with pytest.raises(Refused, match=r"6 at most in black and white.*classes not 7"):
        compile_svg(f'#map(shades: (values: ({values}), unit: "u", classes: 7), print: "bw")')
    with pytest.raises(Refused, match=r"breaks \(one to 5 numbers"):
        compile_svg(f'#map(shades: (values: ({values}), unit: "u", breaks: (1, 2, 3, 4, 5, 6)), print: "bw")')


def test_shades_diverge_from_a_centre():
    """centre: the classes under it red, those over it blue, each darker the further from it
    (the same step as dark on both sides), one holding it pale; with classes, the centre one of
    their bounds, the classes shared by its sides' places; in black and white, those over it
    lined, told from those under it."""
    values = '"France": 1, "Spain": 2, "Portugal": 3, "Italy": 4, "Germany": 5, "Poland": 6'
    shaded = lambda extra, more="": compile_svg(  # noqa: E731
        f'#map(shades: (values: ({values}), unit: "u"{extra}), labels: false{more})'
    )
    # Two classes either side of 3.5: the darkest red and blue at the ends, the lighter beside the centre
    two = shaded(", breaks: (2, 3.5, 5), centre: 3.5")
    for colour in ("#67001f", "#053061"):
        assert colour in _fills(two), colour
    # The centre within a class: that class pale
    assert "#f7f7f7" in _fills(shaded(", breaks: (2, 5), centre: 3.5"))
    # With classes, the centre a bound: three classes each side of it
    assert shaded(", classes: 6, centre: 3.5") == shaded(", breaks: (2, 3, 3.5, 5, 6), centre: 3.5")
    # In black and white: greys under the centre, lined over it
    bw = shaded(", breaks: (3.5,), centre: 3.5", ', print: "bw"')
    plain = shaded(", breaks: (3.5,)", ', print: "bw"')
    assert bw.count("<pattern") > plain.count("<pattern")


def test_shades_never_circle_a_country_too_small_to_see():
    """A shaded country too small to see on the map (Malta, Barbados, Singapore on a world map)
    is drawn as it is, no ring around it (a choropleth shows how values spread: a ring each,
    sixty on a world map of every country's value, covered it); a group's country, Malta among
    Europe's, keeps its ring."""
    small = '"Malta": 2, "Luxembourg": 3, "Barbados": 4, "Singapore": 5'
    shaded = compile_svg(f'#map(shades: (values: ("France": 1, {small}, "Brazil": 6), unit: "u"), labels: false)')
    assert 'stroke-width="1.4"' not in shaded
    grouped = compile_svg('#map(groups: ((legend: "G", countries: ("France", "Malta")),), labels: false)')
    assert 'stroke-width="1.4"' in grouped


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
        ('(values: ("France": 1), unit: "u", classes: 10)', r"classes: 2 to 9 .*classes not 10"),
        ('(values: ("France": 1), unit: "u", breaks: (5, 2))', r"breaks \(one to 8 numbers, rising\)"),
        ('(values: ("France": 1), unit: "u", breaks: (1, 2, 3, 4, 5, 6, 7, 8, 9))', r"breaks \(one to 8 numbers"),
        ('(values: ("France": 1), unit: "u", centre: "mean")', r"center not"),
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


@pytest.mark.parametrize(
    "item",
    [
        'groups: ((legend: "G", countries: ("France",), {}: "green"),)',
        'zones: ((legend: "Z", countries: ("France",), {}: "green"),)',
        'routes: ((legend: "R", places: ("Lisbonne", "Gênes"), {}: "green"),)',
        'flows: ((from: "Espagne", to: "Italie", legend: "F", {}: "green"),)',
    ],
)
def test_american_spellings_taken_for_the_british(item):
    """color and center, as Typst writes them, are the atlas's colour and centre: the same map;
    both given, refused, said."""
    drawn = lambda key: compile_svg(f"#map({item.format(key)}, labels: false)")  # noqa: E731
    assert drawn("color") == drawn("colour")
    with pytest.raises(Refused, match=r'"color" and "colour" are the same, given twice'):
        compile_svg(f"#map({item.format('color: "red", colour')})")


def test_american_center_and_print_color():
    shaded = lambda key: compile_svg(  # noqa: E731
        f'#map(shades: (values: ("France": 1, "Spain": 3), unit: "u", breaks: (2,), {key}: 2), labels: false)'
    )
    assert shaded("center") == shaded("centre")
    assert compile_svg('#map(countries: ("France",), print: "color")') == compile_svg('#map(countries: ("France",))')


def test_ten_colours_purple_and_gray_after_okabe_and_itos():
    """A purple and a gray after Okabe and Ito's eight: ten groups, each its own colour, and in
    black and white each its own pattern; "purple" and "gray" (or "grey") asked by name; a map
    of eight groups or fewer keeps its colours."""
    names = ("France", "Spain", "Portugal", "Italy", "Germany", "Poland", "Austria", "Belgium", "Netherlands", "Sweden")
    groups = ", ".join(f'(legend: "{n}", countries: ("{n}",))' for n in names)
    plain = set(
        _fills(
            compile_svg(
                f"#map(countries: ({', '.join(repr(n).replace(chr(39), chr(34)) for n in names)}), labels: false)"
            )
        )
    )
    assert len(set(_fills(compile_svg(f"#map(groups: ({groups}), labels: false)"))) - plain) == 10
    hatched = compile_svg(f'#map(groups: ({groups}), print: "bw", labels: false)')
    assert len(set(re.findall(r'<pattern id="([^"]+)"', hatched))) >= 10
    asked = lambda colour: compile_svg(  # noqa: E731
        f'#map(groups: ((legend: "A", countries: ("France",), colour: "{colour}"),), labels: false)'
    )
    assert asked("purple") != asked("pink")
    assert asked("grey") == asked("gray") != asked("purple")
