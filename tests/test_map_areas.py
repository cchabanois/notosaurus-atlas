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
        (
            f'zones: ((legend: "Z", shape: {_geojson({"type": "Point", "coordinates": [2, 48]})}),)',
            r"holds no Polygon nor MultiPolygon; it holds .Point. only",
        ),
        (
            f'lines: ((name: "L", shape: {_geojson({"type": "Polygon", "coordinates": [SQUARE]})}),)',
            r"holds no LineString nor MultiLineString; it holds .Polygon. only",
        ),
        (
            f'lines: ((name: "L", shape: {_geojson({"type": "LineString", "coordinates": [[2, 48]]})}),)',
            r"its shape's lines are empty or go through one point each: a line goes through two at least",
        ),
        (
            f'zones: ((legend: "Z", shape: {_geojson({"type": "Polygon", "coordinates": [[[2, 48], [3, 48]]]})}),)',
            r"its shape's polygons are empty or their outer rings go round fewer than three points",
        ),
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


def _square(x: float, y: float, properties: dict) -> dict:
    """A Feature: a square a degree wide, its south-west corner at (x, y), and its properties."""
    ring = [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]
    return {"type": "Feature", "properties": properties, "geometry": {"type": "Polygon", "coordinates": [ring]}}


CANTONS = {
    "type": "FeatureCollection",
    "features": [
        _square(2, 45, {"nom": "A", "densite": 10}),
        _square(3, 45, {"nom": "B", "densite": 50}),
        _square(4, 45, {"nom": "C", "densite": 90}),
        _square(2, 46, {"nom": "A", "densite": 30}),
        _square(3, 46, {"nom": "D"}),
    ],
}


def test_zones_by_a_property_of_their_features():
    """zones' key: a zone each value of the features' property, in the order they first come,
    its legend that value, the features sharing it one zone; the same map as the zones asked one
    by one."""
    by_key = compile_svg(f'#map(countries: "France", zones: ((shape: {_geojson(CANTONS)}, key: "nom"),))')
    feature = lambda *fs: _geojson({"type": "FeatureCollection", "features": [CANTONS["features"][i] for i in fs]})  # noqa: E731
    one_by_one = compile_svg(
        f'#map(countries: "France", zones: ((legend: "A", shape: {feature(0, 3)}), (legend: "B", shape: {feature(1)}), '
        f'(legend: "C", shape: {feature(2)}), (legend: "D", shape: {feature(4)})))'
    )
    assert by_key == one_by_one


@pytest.mark.parametrize(
    ("zone", "said"),
    [
        ('(shape: {}, key: "nom", legend: "Z")', r"its legend and color their own; no .legend."),
        ('(shape: {}, key: "nom", color: "red")', r"its legend and color their own; no .color."),
        (
            '(shape: {}, key: "région")',
            r"its feature 1 has no property .région. \(text or a number\), only .nom., .dens",
        ),
        ('(key: "nom")', r"key names a property of a shape's features"),
    ],
)
def test_zones_by_a_property_wrongly_asked_said(zone, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: "France", zones: ({zone.format(_geojson(CANTONS))},))')


def test_a_lenient_map_leaves_out_an_unknown_key_of_zones_by_a_key():
    """lenient: an unknown key of zones by a key (fill:) left out, said, as any zone's is; a
    legend or a color still refused, each zone's its own."""
    from test_map_lenient import _left_out

    zones = f'shape: {_geojson(CANTONS)}, key: "nom"'
    lenient = f'#map(countries: "France", zones: (({zones}, fill: "red"),), lenient: true)'
    assert compile_svg(lenient) == compile_svg(f'#map(countries: "France", zones: (({zones}),), lenient: true)')
    ((left,),) = _left_out(lenient)
    assert left["kind"] == "key" and left["name"] == "fill"
    with pytest.raises(Refused, match=r"its legend and color their own; no .color."):
        compile_svg(f'#map(countries: "France", zones: (({zones}, color: "red"),), lenient: true)')


def test_shades_of_six_thousand_features_each_its_name_read_once():
    """geojson-by finds each name's place by a dictionary: a shape of 6,000 features, each its own
    name (a country's communes), shaded by their names in a few seconds; it looked each up among
    those before it, ten times as long."""
    import time

    features = [_square(-4 + (i % 80) * 0.11, 42 + (i // 80) * 0.08, {"nom": f"c{i}", "v": i}) for i in range(6000)]
    shape = _geojson({"type": "FeatureCollection", "features": features})
    started = time.monotonic()
    compile_svg(f'#map(shades: (shape: {shape}, key: "nom", value: "v", unit: "u"), labels: false)')
    assert time.monotonic() - started < 20


def test_shades_of_ones_own_shapes():
    """shades' shape: its features shaded as countries are, a value each, by their name (key's
    property, in values) or their own (the property `value` names); those without a value not drawn; framed
    on them; the legend's classes as ever."""
    by_property = compile_svg(
        f'#map(countries: "France", shades: (shape: {_geojson(CANTONS)}, value: "densite", unit: "u", breaks: (40,)))'
    )
    # (by their names, the two "A" one feature: its value the same for both)
    by_name = compile_svg(
        f'#map(countries: "France", shades: (shape: {_geojson(CANTONS)}, key: "nom", '
        'values: ("A": 10, "B": 50, "C": 90), unit: "u", breaks: (40,)))'
    )
    assert by_property == by_name
    # (each class's shade, light then dark, on the four squares valued, the legend's samples too)
    assert by_property.count('fill="#fff3c4"') == 2 + 1 and by_property.count('fill="#4a0d12"') == 2 + 1
    # (none in its classes but D: drawn nowhere, the map the same without it)
    without_d = {**CANTONS, "features": CANTONS["features"][:4]}
    shades = f'shades: (shape: {_geojson(without_d)}, value: "densite", unit: "u", breaks: (40,))'
    assert by_property == compile_svg(f'#map(countries: "France", {shades})')
    # (a map of them alone, framed on them; in black and white, in grays)
    alone = compile_svg(f'#map(shades: (shape: {_geojson(CANTONS)}, value: "densite", unit: "u"), print: "bw")')
    assert alone.count("<path") > 4


@pytest.mark.parametrize(
    ("shades", "said"),
    [
        ('shape: {}, key: "nom", values: ("A": 1, "Z": 2)', r"no feature's .nom. is .Z.; theirs are .A., .B., .C."),
        ('shape: {}, value: "surface"', r"no feature has a number as its property .surface."),
        # (a property's name in values, as circles' values: "population" was: refused, value said)
        (
            'shape: {}, values: "densite"',
            r"values are each feature's, by its name.*the property holding them is value: .densite.",
        ),
        (
            'shape: {}, values: ("A": 1), value: "densite"',
            r"values \(each feature's, by its name\) or value .*, not both",
        ),
        ("shape: {}, value: 3", r"value is the name of the property holding each feature's value, not 3"),
        ('shape: {}, key: "nom", values: 3', r"; values not 3"),
        ('key: "nom", values: ("France": 1)', r"shades' key and value name properties of its shape's features"),
        ('value: "densite"', r"shades' key and value name properties of its shape's features"),
    ],
)
def test_shades_of_ones_own_shapes_wrongly_asked_said(shades, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(shades: ({shades.format(_geojson(CANTONS))}, unit: "u"))')


def test_a_lenient_map_leaves_out_a_shades_name_no_feature_has():
    """lenient: a name in shades' values that no feature of its shape has is left out, said in
    the map's metadata as a feature, the rest drawn, as a country's name the atlas lacks is."""
    from test_map_lenient import _left_out

    shades = f'shape: {_geojson(CANTONS)}, key: "nom", unit: "u", breaks: (40,)'
    lenient = f'#map(shades: ({shades}, values: ("A": 10, "B": 50, "Z": 2)), lenient: true)'
    assert compile_svg(lenient) == compile_svg(f'#map(shades: ({shades}, values: ("A": 10, "B": 50)), lenient: true)')
    ((left,),) = _left_out(lenient)
    assert left["kind"] == "feature" and left["name"] == "Z" and 'no feature\'s "nom" is "Z"' in left["said"]


SITES = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {"name": "Alésia", "n": 1},
            "geometry": {"type": "Point", "coordinates": [4.5, 47.54]},
        },
        {
            "type": "Feature",
            "properties": {"name": "Gergovie", "n": 2},
            "geometry": {"type": "MultiPoint", "coordinates": [[3.12, 45.71]]},
        },
    ],
}


def test_points_of_ones_own_shape():
    """points' shape: a point by its coordinates each of its Points and MultiPoints' parts, named
    by key's property ("name" by default, a number written), their icon and legend the same; key:
    none, unnamed, their icon alone: the same map as each point asked by its coordinates."""
    one_by_one = compile_svg(
        '#map(countries: "France", points: ((at: (47.54, 4.5), name: "Alésia"), (at: (45.71, 3.12), name: "Gergovie")))'
    )
    assert compile_svg(f'#map(countries: "France", points: ((shape: {_geojson(SITES)}),))') == one_by_one
    numbered = compile_svg(f'#map(countries: "France", points: ((shape: {_geojson(SITES)}, key: "n"),))')
    assert numbered == compile_svg(
        '#map(countries: "France", points: ((at: (47.54, 4.5), name: "1"), (at: (45.71, 3.12), name: "2")))'
    )
    icons = compile_svg(
        f'#map(countries: "France", points: ((shape: {_geojson(SITES)}, key: none, icon: "castle", legend: "Oppida"),))'
    )
    assert icons == compile_svg(
        '#map(countries: "France", points: ((at: (47.54, 4.5), icon: "castle", legend: "Oppida"), '
        '(at: (45.71, 3.12), icon: "castle", legend: "Oppida")))'
    )


@pytest.mark.parametrize(
    ("point", "said"),
    [
        (
            '(shape: {}, key: "nom")',
            r"its feature 1 has no property .nom. \(text or a number\) to name it, only .name.",
        ),
        ("(shape: {}, key: none)", r"key: none leaves them unnamed, an icon shows them"),
        ('(shape: {}, at: "Paris")', r"at a place or coordinates, or a shape's Points named by key; not both"),
        ("(shape: {}, size: 2)", r"points of a shape hold a shape, a key, an icon and a legend"),
    ],
)
def test_points_of_ones_own_shape_wrongly_asked_said(point, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: "France", points: ({point.format(_geojson(SITES))},))')


LAMBERT_93 = {
    "type": "Polygon",
    "coordinates": [[[652000, 6862000], [700000, 6862000], [700000, 6900000], [652000, 6862000]]],
}


@pytest.mark.parametrize(
    "asked",
    [
        'zones: ((legend: "Z", shape: {}),)',
        'zones: ((shape: {}, key: "nom"),)',
        'shades: (shape: {}, key: "nom", values: ("A": 1), unit: "u")',
    ],
)
@pytest.mark.parametrize(
    ("shape", "said"),
    [
        # (a projection's meters, as QGIS exports them in Lambert-93)
        (
            {"type": "FeatureCollection", "features": [_square(2, 45, {"nom": "A"}) | {"geometry": LAMBERT_93}]},
            r"\(652000, 6862000\) is no longitude and latitude; .* in degrees \(WGS 84, EPSG:4326\)",
        ),
        # (its crs said, GeoJSON's of 2008: another than WGS 84's refused, its coordinates whatever they are)
        (
            {**CANTONS, "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::2154"}}},
            r"its crs is .urn:ogc:def:crs:EPSG::2154.; .*export it in WGS 84",
        ),
    ],
)
def test_a_projected_geojson_said_as_such(asked, shape, said):
    """A GeoJSON in a projection's meters (Lambert-93, Web Mercator: QGIS's exports) or saying
    another crs than WGS 84's is refused, said: exported in WGS 84 (EPSG:4326)."""
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: "France", {asked.format(_geojson(shape))})')


def test_a_geojson_in_wgs_84_its_crs_said_taken():
    """A crs saying WGS 84 (CRS84, EPSG:4326), as QGIS writes it, is taken: the same map."""
    said = {**CANTONS, "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}}}
    zones = lambda shape: compile_svg(f'#map(countries: "France", zones: ((shape: {_geojson(shape)}, key: "nom"),))')  # noqa: E731
    assert zones(said) == zones(CANTONS)
    lines = lambda crs: compile_svg(  # noqa: E731
        '#map(countries: "France", lines: ((name: "L", shape: '
        + _geojson({"type": "LineString", "coordinates": [[2, 45], [4, 46]], **crs})
        + "),))"
    )
    assert lines({"crs": {"type": "name", "properties": {"name": "EPSG:4326"}}}) == lines({})
    with pytest.raises(Refused, match=r"its crs is .EPSG:3857."):
        lines({"crs": {"type": "name", "properties": {"name": "EPSG:3857"}}})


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


def _under_dots(svg: str) -> list[tuple[int, tuple[int, int, int]]]:
    """Each red dot's height on the page and the colour just under it (its land's), in pixels:
    the map drawn with no names."""
    import io

    from atlas_typst import to_png
    from PIL import Image

    image = Image.open(io.BytesIO(to_png(svg))).convert("RGB")
    red = {(x, y) for x in range(image.width) for y in range(image.height) if image.getpixel((x, y)) == (214, 47, 47)}
    dots = []
    while red:  # (each dot: its red pixels, joined)
        todo, dot = [red.pop()], []
        while todo:
            x, y = todo.pop()
            dot.append((x, y))
            near = [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (x + dx, y + dy) in red]
            red -= set(near)
            todo += near
        x = sum(p[0] for p in dot) // len(dot)
        bottom = max(p[1] for p in dot)
        dots.append((bottom, image.getpixel((x, bottom + 10))))  # (clear of its white ring)
    return sorted(dots)


@pytest.mark.parametrize(
    "drawn",
    [
        'groups: ((legend: "L", countries: "Lesotho"), (legend: "S", countries: "South Africa"))',
        'groups: ((legend: "S", countries: "South Africa"), (legend: "L", countries: "Lesotho"))',
        'countries: "South Africa"',
    ],
    ids=["its group first", "its group last", "the country around shown"],
)
def test_a_country_lying_in_another_drawn_over_it(drawn):
    """A country holds no holes (its outer rings alone): Lesotho lies in South Africa's. Drawn
    the largest first, whatever its kind (a group's, shown white, grey around) or its group's
    place, it shows over it; it was hidden when South Africa came after (its group last, or
    South Africa shown white over the grey around)."""
    svg = compile_svg(f'#map({drawn}, cities: ("Johannesburg", "Maseru"), labels: false, zoom: false)')
    (_, johannesburg), (_, maseru) = _under_dots(svg)  # (Johannesburg the northern)
    assert maseru != johannesburg


def _collection(*features: dict) -> dict:
    return {"type": "FeatureCollection", "features": list(features)}


NULL = {"type": "Feature", "properties": None, "geometry": None}
POINT = {"type": "Feature", "properties": {"name": "P"}, "geometry": {"type": "Point", "coordinates": [2, 46]}}


def test_a_feature_without_geometry_draws_nothing_and_is_never_asked_its_key():
    """A feature whose geometry is null (GeoJSON allows it), or of a kind not asked, draws
    nothing: its key never asked (a zone by key, points, shades by key); the map the same as
    without it. It stopped the map, "no property", lenient or not."""
    zones = lambda *f: compile_svg(  # noqa: E731
        f'#map(countries: "France", zones: ((shape: {_geojson(_collection(*f))}, key: "nom"),))'
    )
    square = _square(2, 45, {"nom": "A"})
    assert zones(square, NULL) == zones(square) == zones(square, POINT)
    points = lambda *f: compile_svg(f'#map(countries: "France", points: ((shape: {_geojson(_collection(*f))}),))')  # noqa: E731
    assert points(POINT, NULL) == points(POINT) == points(POINT, square)


def test_a_feature_without_its_key_left_out_by_a_lenient_map_said():
    """A feature drawn but without its key: refused, said; lenient, left out (a "feature"),
    the rest drawn, said in the map's metadata: a zone by key, points by key, shades by key."""
    from test_map_lenient import _left_out

    shape = _geojson(_collection(_square(2, 45, {"nom": "A"}), _square(3, 45, {"x": 1})))
    for asked in (
        f'zones: ((shape: {shape}, key: "nom"),)',
        f'shades: (shape: {shape}, key: "nom", values: ("A": 1), unit: "u")',
        f"points: ((shape: {_geojson(_collection(POINT, POINT | {'properties': {}}))}),)",
    ):
        with pytest.raises(Refused, match=r"its feature 2 has no property"):
            compile_svg(f'#map(countries: "France", {asked})')
        ((left,),) = _left_out(f'#map(countries: "France", {asked}, lenient: true)')
        assert left["kind"] == "feature" and left["name"] == "2", asked


@pytest.mark.parametrize(
    "asked",
    [
        'zones: ((shape: {}, key: "nom"),)',
        'zones: ((legend: "Z", shape: {}),)',
        "points: ((shape: {}),)",
        'shades: (shape: {}, values: ("A": 1), unit: "u")',
        'lines: ((name: "L", shape: {}),)',
    ],
)
def test_an_empty_shape_said(asked):
    """An empty FeatureCollection (or features without geometry) refused, said: no geometry at
    all; points of it drew nothing, said nothing; shades' said "theirs are " and nothing."""
    with pytest.raises(Refused, match=r"its shape holds no .*, no geometry at all"):
        compile_svg(f'#map(countries: "France", {asked.format(_geojson(_collection(NULL)))})')


def test_a_shape_mixing_kinds_keeps_those_asked():
    """A shape mixing kinds (an OpenStreetMap or a QGIS export's Polygons and Points): each
    parameter takes its own (a zone its polygons, points its Points, a line its LineStrings), the
    others left out; it was refused whole."""
    line = {"type": "Feature", "properties": {}, "geometry": {"type": "LineString", "coordinates": [[2, 45], [4, 46]]}}
    square = _square(2, 45, {})
    mixed = _geojson(_collection(square, POINT, line))
    assert compile_svg(f'#map(countries: "France", zones: ((legend: "Z", shape: {mixed}),))') == compile_svg(
        f'#map(countries: "France", zones: ((legend: "Z", shape: {_geojson(_collection(square))}),))'
    )
    assert compile_svg(f'#map(countries: "France", points: ((shape: {mixed}),))') == compile_svg(
        f'#map(countries: "France", points: ((shape: {_geojson(_collection(POINT))}),))'
    )
    assert compile_svg(f'#map(countries: "France", lines: ((name: "L", shape: {mixed}),))') == compile_svg(
        f'#map(countries: "France", lines: ((name: "L", shape: {_geojson(_collection(line))}),))'
    )


def test_shades_take_a_number_written_as_text_and_say_a_value_lacking():
    """shades by value: a number written as text ("12.5", as a file made from a table gives
    it) taken, the same map as the number; a feature without one not drawn as ever, and,
    lenient, said in the map's metadata (a "feature"): it was dropped without a word."""
    from test_map_lenient import _left_out

    shades = lambda d: compile_svg(  # noqa: E731
        '#map(countries: "France", shades: (shape: '
        + _geojson(_collection(_square(2, 45, {"nom": "A", "d": d}), _square(3, 45, {"nom": "B", "d": 30})))
        + ', value: "d", unit: "u", breaks: (20,)))'
    )
    assert shades("12.5") == shades(12.5) != shades(25)
    shape = _geojson(_collection(_square(2, 45, {"nom": "A", "d": 10}), _square(3, 45, {"nom": "B", "d": "n/a"})))
    ((left,),) = _left_out(f'#map(countries: "France", shades: (shape: {shape}, value: "d", unit: "u"), lenient: true)')
    assert left["kind"] == "feature" and "no number as its property" in left["said"]
