"""notosaurus-atlas: a map's projection: equirectangular as ever on a country or a region, an
Albers equal-area conic on a large frame of the middle latitudes (Russia, Canada, the United
States, Europe), Equal Earth on the world, `projection` asking one."""

import math
import re

import pytest
from atlas_typst import FOLDERS, PRESENT, Refused, compile_svg, internals
from map_helpers import _labels, _marks


def _projected(box: tuple[float, float, float, float], *points: tuple[float, float], asked: str = "auto"):
    """map-projection on a frame around a box (degrees: west, south, east, north), as frame-extent
    would make it: its projection's name, and each point (degrees) on its plane and back."""
    x0, y0, x1, y1 = box
    asked = "auto" if asked == "auto" else f'"{asked}"'
    found = internals(
        "#let s = atlas-scale\n"
        f"#let k = calc.cos(({y0} + {y1}) / 2 * 1deg)\n"
        f"#let m = (boxes: (({x0} * s, {y0} * s, {x1} * s, {y1} * s),), pole: none, s: s, k: k,"
        f" cx: ({x0} + {x1}) / 2 * s * k, cy: ({y0} + {y1}) / 2 * s, w: ({x1} - {x0}) * s * k * 1.2,"
        f" h: ({y1} - {y0}) * s * 1.2, moving: false, projection-asked: {asked}, states: () => atlas().countries,"
        " borders: () => none, shown: (), grouped: (), areas: (), group-areas: (), zoomed: none, year: none,"
        " framed: false, towns: ())\n"
        "#let p = map-projection(m, 300pt, 250pt)\n"
        "#let on(q) = (p.flats)(((q.at(0) * s, q.at(1) * s),)).first()\n"
        "#metadata((p.projection, ("
        + "".join(
            f"(on(({x}, {y})), if p.unflat == none {{ none }} else {{ (p.unflat)(on(({x}, {y}))) }}),"
            for x, y in points
        )
        + "))) <found>"
    )
    return found[0], found[1]


def test_a_large_frame_of_the_middle_latitudes_is_an_albers_conic():
    """Russia's frame (27°–190° of longitude, 41°–82° of latitude) is an Albers conic: each point
    back where it was; a parallel an arc (its ends higher than its middle, north of the
    equator), each area as large as it is (a degree's square at 60° half as large as at 0°'s
    neighbour 30°… as the sphere has them)."""
    middle = (27 + 190) / 2
    name, found = _projected(
        (27, 41, 190, 82),
        (middle, 60),
        (middle - 40, 60),
        (middle + 40, 60),
        (middle, 30),
        (middle + 1, 30),
        (middle, 31),
        (middle, 70),
        (middle + 1, 70),
        (middle, 71),
    )
    assert name == "albers"
    assert all(back is not None for _, back in found)
    assert [round(c / 100, 6) for c in found[0][1]] == [middle, 60]
    (_, mid), (_, west), (_, east) = (p for p, _ in found[:3])
    assert west > mid and east > mid and west == pytest.approx(east)

    # (a degree's square's area on the plane, at 30° and at 70°, as on the sphere: sin(31°) - sin(30°)…)
    def area(a, b, c):
        return abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]))

    low = area(*(p for p, _ in found[3:6]))
    high = area(*(p for p, _ in found[6:9]))
    sphere = (math.sin(math.radians(71)) - math.sin(math.radians(70))) / (
        math.sin(math.radians(31)) - math.sin(math.radians(30))
    )
    assert high / low == pytest.approx(sphere, rel=0.02)


@pytest.mark.parametrize(
    ("box", "why"),
    [
        ((-5, 42, 8, 51), "France: a country"),
        ((-76, -56, -66, -17), "Chile: 10° of longitude"),
        ((95, -11, 141, 6), "Indonesia: 17° of latitude"),
    ],
)
def test_a_country_a_long_land_and_the_world_stay_equirectangular(box, why):
    assert _projected(box)[0] == "equirectangular", why


@pytest.mark.parametrize(
    ("box", "why"),
    [
        ((-18, -35, 52, 37), "Africa"),
        ((-82, -56, -34, 13), "South America"),
        ((25, -11, 150, 78), "Asia whole, down to the equator: no conic"),
    ],
)
def test_a_continent_the_conic_leaves_is_lambert_s_azimuthal_equal_area(box, why):
    """A continent neither the conic nor Equal Earth takes, 30° of latitude and of longitude at
    least, is Lambert's azimuthal equal-area, centred on its frame: each point back where it was;
    its middle meridian straight down the middle; a degree's square at its edge (40° south of
    Africa's middle) as large against one at its middle as on the sphere."""
    x0, y0, x1, y1 = box
    (mx, my) = ((x0 + x1) / 2, (y0 + y1) / 2)
    name, found = _projected(
        box,
        (mx, my),
        (mx, my + 20),
        (mx, my - 20),
        (mx, my),
        (mx + 1, my),
        (mx, my + 1),
        (mx, y0),
        (mx + 1, y0),
        (mx, y0 + 1),
    )
    assert name == "lambert", why
    assert all(
        back is not None and back[0] / 100 == pytest.approx(q[0], abs=1e-6)
        for (_, back), q in zip(
            found,
            [
                (mx, my),
                (mx, my + 20),
                (mx, my - 20),
                (mx, my),
                (mx + 1, my),
                (mx, my + 1),
                (mx, y0),
                (mx + 1, y0),
                (mx, y0 + 1),
            ],
            strict=True,
        )
    ), why
    (middle, _), (north, _), (south, _) = found[:3]
    assert north[0] == pytest.approx(middle[0]) and south[0] == pytest.approx(middle[0])

    def area(a, b, c):
        return abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]))

    ratio = area(*(p for p, _ in found[6:9])) / area(*(p for p, _ in found[3:6]))
    sphere = (math.sin(math.radians(y0 + 1)) - math.sin(math.radians(y0))) / (
        math.sin(math.radians(my + 1)) - math.sin(math.radians(my))
    )
    assert ratio == pytest.approx(sphere, rel=0.03), why


def test_projection_asked():
    """`projection: "albers"` on France's frame, `"equirectangular"` on Russia's."""
    assert _projected((-5, 42, 8, 51), asked="albers")[0] == "albers"
    assert _projected((27, 41, 190, 82), asked="equirectangular")[0] == "equirectangular"
    assert _projected((-5, 42, 8, 51), asked="lambert")[0] == "lambert"
    assert _projected((-18, -35, 52, 37), asked="equirectangular")[0] == "equirectangular"
    # (the conic's frames the conic's still: Russia)
    assert _projected((27, 41, 190, 82))[0] == "albers"


def test_maps_drawn_on_their_projection():
    """Russia and the United States drawn on the conic (another map than the equirectangular
    one asked); France as ever, the same SVG asked equirectangular or not."""
    for body in ('#map(countries: "Russia")', '#map(countries: "United States")'):
        assert compile_svg(body) != compile_svg(body[:-1] + ', projection: "equirectangular")')
    france = '#map(countries: "France", cities: ("Paris",))'
    assert compile_svg(france) == compile_svg(france[:-1] + ', projection: "equirectangular")')


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        (
            'projection: "mercator"',
            r'projection is auto .*"equirectangular", "albers", "lambert" or "equal-earth", not "mercator"',
        ),
        ('pole: "north", projection: "albers"', r"a map centered on a pole is azimuthal: projection: auto"),
        ('pole: "north", projection: "lambert"', r"a map centered on a pole is azimuthal: projection: auto"),
        # (the pole checked first: "a map centered on a pole is azimuthal" before, of no pole)
        ('pole: "east", projection: "albers"', r'pole is "north" or "south" \(a map centered on it\), not "east"'),
    ],
)
def test_a_projection_wrongly_asked_said(asked, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: ("Norway",), {asked})')


def test_the_world_is_equal_earth():
    """The world's frame is Equal Earth: each point back where it was; its parallels straight (a
    parallel's points at one height), its meridians curving to the poles (the 180th nearer the
    middle at 60° than at the equator); a degree's square at 60° half as large as at the
    equator, as on the sphere."""
    name, found = _projected(
        (-180, -56, 180, 84),
        (40, 30),
        (-120, 30),
        (180, 0),
        (180, 60),
        (0, 0),
        (1, 0),
        (0, 1),
        (0, 60),
        (1, 60),
        (0, 61),
    )
    assert name == "equal-earth"
    assert all(back is not None for _, back in found)
    assert [round(c / 100, 6) for c in found[0][1]] == [40, 30]
    (_, a), (_, b) = (p for p, _ in found[:2])
    assert a == pytest.approx(b)
    (equator, _), (sixty, _) = (p for p, _ in found[2:4])
    assert sixty < equator

    def area(a, b, c):
        return abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]))

    low, high = area(*(p for p, _ in found[4:7])), area(*(p for p, _ in found[7:10]))
    sphere = (math.sin(math.radians(61)) - math.sin(math.radians(60))) / math.sin(math.radians(1))
    assert high / low == pytest.approx(sphere, rel=0.02)


def test_world_maps_drawn_on_equal_earth_whole():
    """A world map (groups across it) drawn on Equal Earth, another map than its equirectangular
    one; its parallels' and meridians' grid labelled; points on either side of the 180th meridian
    framed the short way, never the world."""
    groups = '#map(groups: ((legend: "A", countries: ("Brazil", "Russia", "Australia")),), labels: false'
    assert compile_svg(groups + ")") != compile_svg(groups + ', projection: "equirectangular")')
    fiji = '#map(points: ((name: "A", at: (-17, 179)), (name: "B", at: (-17, -179))))'
    assert compile_svg(fiji) == compile_svg(fiji[:-1] + ', projection: "equirectangular")')


def test_a_conic_as_wide_as_the_equirectangular_draws_its_coarse_outlines():
    """A conic's frame is wide by the longitudes its middle parallel spans, as the
    equirectangular's: Russia, some 170°, drawn on its coarse outlines as before, about as many
    segments; its plane's width, a third narrower, drew its full one, twice as many and twice as
    long to compile. Europe, under 120°, on its own outlines as ever."""
    segments = lambda body: len(re.findall(r"[lL] ", compile_svg(body)))  # noqa: E731
    conic = segments('#map(countries: "Russia", labels: false)')
    flat = segments('#map(countries: "Russia", labels: false, projection: "equirectangular")')
    assert conic < 1.3 * flat, (conic, flat)
    # (its corners' longitudes, a cone's spread far apart in the north, would have made it coarse)
    europe = segments('#map(frame: "Europe", labels: false)')
    assert europe > 0.7 * segments('#map(frame: "Europe", labels: false, projection: "equirectangular")')


def test_a_frame_asked_on_a_conic_shows_its_lands_whole():
    """Europe asked as a frame, on its conic: its western edge (Cabo da Roca) within the map, the
    cities asked in it drawn, Lisbon and Tromsø, a grid's or a country's too. Its middle parallel
    and meridian alone were fitted: the meridian of its western edge, further west the further
    south on the cone, left Portugal out, Lisbon asked dropped unsaid."""
    x0, y0, x1, y1 = internals(
        "#let m = (past: false, about: (), states: () => atlas().countries)\n"
        '#metadata(asked-frame-lookup(m, "Europe").first().map(v => v / atlas-scale)) <found>'
    )
    projection, inside = internals(
        "#let s = atlas-scale\n"
        f"#let k = calc.cos(({y0} + {y1}) / 2 * 1deg)\n"
        f"#let m = (boxes: (({x0} * s, {y0} * s, {x1} * s, {y1} * s),), pole: none, s: s, k: k,"
        f" cx: ({x0} + {x1}) / 2 * s * k, cy: ({y0} + {y1}) / 2 * s, w: ({x1} - {x0}) * s * k * 1.2,"
        f" h: ({y1} - {y0}) * s * 1.2, moving: false, projection-asked: auto, states: () => atlas().countries,"
        " borders: () => none, shown: (), grouped: (), areas: (), group-areas: (), zoomed: none, year: none,"
        " framed: true, towns: ())\n"
        "#let p = map-projection(m, 300pt, 250pt)\n"
        f"#metadata((p.projection, (p.insides)((({x0} * s, 38.78 * s),)).first())) <found>"
    )
    assert projection == "albers" and inside
    for body in (
        '#map(frame: "Europe", cities: ("Lisbon", "Tromsø"))',
        '#map(frame: "Europe", cities: ("Lisbon", "Tromsø"), grid: true, width: 16cm, height: 9cm)',
        '#map(frame: "Europe", countries: "France", cities: ("Lisbon, PT", "Tromsø, NO"))',
    ):
        svg = compile_svg(body)
        assert len([r for _, _, r in _marks(svg) if r != 4]) == 2 and len(_labels(svg)) >= 2, body


def _plane(*boxes: tuple[float, float, float, float], asked: str = "auto", width: str = "300pt", height: str = "250pt"):
    """map-projection on boxes (degrees: west, south, east, north), framed as frame-extent would:
    its projection's name, its frame in degrees, its width and height in degrees."""
    asked = "auto" if asked == "auto" else f'"{asked}"'
    listed = "".join(f"({x0} * s, {y0} * s, {x1} * s, {y1} * s)," for x0, y0, x1, y1 in boxes)
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    found = internals(
        "#let s = atlas-scale\n"
        f"#let k = calc.cos(({y0} + {y1}) / 2 * 1deg)\n"
        f"#let m = (boxes: ({listed}), pole: none, s: s, k: k,"
        f" cx: ({x0} + {x1}) / 2 * s * k, cy: ({y0} + {y1}) / 2 * s, w: calc.max(({x1} - {x0}) * 1.2, 4.8) * s * k,"
        f" h: calc.max(({y1} - {y0}) * 1.2, 4.8) * s, moving: false, projection-asked: {asked},"
        " states: () => atlas().countries,"
        " borders: () => none, shown: (), grouped: (), areas: (), group-areas: (), zoomed: none, year: none,"
        " framed: false, towns: ())\n"
        f"#let p = map-projection(m, {width}, {height})\n"
        "#metadata((p.projection, p.frame.map(v => v / s), p.w / s, p.h / s)) <found>"
    )
    return found


def test_a_route_across_the_pacific_on_equal_earth_drawn_whole():
    """On Equal Earth's world a route across the 180th meridian (Magellan's, from the Strait of
    Magellan to Guam) is cut there, each piece on its side of the oval: it ran off the oval
    over the white, Guam, Manila, the Cape and Seville lost."""
    svg = compile_svg(
        '#map(routes: ((legend: "Magellan", places: ("Seville", "Rio de Janeiro", "Strait of Magellan", "Guam",'
        ' "Manila", "Cape of Good Hope", "Seville"), by: "sea"), (legend: "Gama", places: ("Lisbon",'
        ' "Cape of Good Hope", "Calicut"), by: "sea"), (legend: "Cook", places: ("Plymouth", "Cape Horn", "Tahiti"),'
        ' by: "sea")), width: 16cm, height: 10cm)'
    )
    magellan = re.findall(r'<path fill="none" stroke="(#[0-9a-f]{6})" stroke-width="1.5"', svg)[0]
    # (its two pieces and its legend's sample)
    assert len(re.findall(f'<path fill="none" stroke="{magellan}" stroke-width="1.5"', svg)) >= 3


def test_equal_earth_s_frame_is_what_its_page_shows():
    """Equal Earth's frame in degrees is its page's, grown to the oval's shape: Russia and the United
    States on a wide page show the world down to the southern tropics, drawn and gridded there;
    its frame stopped at what was asked, Australia and the equator left out."""
    projection, (_, south, _, _), _, _ = _plane((-180, 18, 180, 82), asked="equal-earth", width="440pt", height="270pt")
    assert projection == "equal-earth" and south < 0, south


@pytest.mark.parametrize("box", [(-180, -90, 180, -60), (-80, -90, 160, -62)])
def test_what_reaches_a_pole_is_centred_on_it(box):
    """Antarctica on no conic (its pole an arc, its ring along it a hole), nor Equal Earth's world
    (a strip under an empty page), nor equirectangular (a strip 360° wide): centred on its pole,
    azimuthal, as `pole: "south"` draws it; `projection: "equirectangular"` its strip as asked."""
    assert _plane(box)[0] == "azimuthal"
    assert _plane(box, asked="equirectangular")[0] == "equirectangular"


def test_a_frame_across_the_180th_meridian_spans_the_short_way():
    """The longitudes what is shown spans, across the 180th meridian the short way round: New
    Zealand and Tonga 21° wide, never a conic (30° at least); 354° measured the long way, they were."""
    assert _plane((166, -47, 179.9, -34), (-176, -21.5, -173.9, -15.5))[0] == "equirectangular"
    # (Australia, New Zealand and Samoa as with Fiji instead: Lambert's, a continent's)
    assert _plane((113, -44, 154, -10), (166, -47, 179.9, -34), (-172.8, -14.1, -171.4, -13.4))[0] == "lambert"


@pytest.mark.parametrize(
    ("box", "asked"),
    [
        ((2.35, 48.85, 2.35, 48.85), "albers"),
        ((5.7, 49.4, 6.5, 50.2), "albers"),
        ((2.35, 45.75, 4.85, 48.85), "lambert"),
    ],
)
def test_a_small_frame_asked_on_a_plane_keeps_its_room(box, asked):
    """A city alone, a small country, two cities asked on a plane: the equirectangular frame's room
    around them, 4° of latitude at least, a city's region, a small country's neighbours; a point alone divided
    by zero, Luxembourg filled the page, Paris and Lyon its corners."""
    projection, _, w, h = _plane(box, asked=asked)
    # (in the plane's units: a degree of longitude at 49° north some 0.66 of one)
    assert projection == asked and min(w, h) >= 3, (w, h)


def test_a_zoom_asked_on_a_projection_asked_refused_said():
    """A zoom asked by its places with a projection asked (it draws on an equirectangular map) is
    refused, said, as with a pole: it was left out unsaid."""
    with pytest.raises(Refused, match=r"a zoom asked by its places is drawn on an equirectangular map"):
        compile_svg('#map(countries: "France", cities: ("Paris", "Versailles"), zoom: "Paris", projection: "lambert")')


def test_a_conic_map_s_crowded_cities_zoomed():
    """Europe on its conic, Paris and its neighbours, Brussels and Flanders' cities too close to be
    told apart: zoom insets as on an equirectangular map, the inset its own; none was drawn on a plane."""
    svg = compile_svg(
        '#map(countries: "Europe", cities: ("Paris", "Versailles", "Saint-Denis", "Marseille", "Lyon",'
        ' "Bruxelles", "Anvers", "Gand"))'
    )
    assert len(re.findall(r'stroke="#3c3c3c"[^>]*stroke-width="0.7"', svg)) >= 2


def test_a_conic_s_bottom_meridians_labelled():
    """The United States on their conic (its middle meridian 96° west): its meridians labelled under
    it too; the south pole sought on Greenwich's meridian fell within the page, every label there dropped."""

    def glyphs(body: str) -> int:
        return len(re.findall(r"<use ", compile_svg(body)))

    # (the grid's labels' glyphs: 29 without its bottom's, 47 with)
    assert glyphs('#map(countries: "United States", grid: true)') - glyphs('#map(countries: "United States")') > 40


def test_equal_earth_s_scale_bar_true_at_its_middle():
    """Equal Earth's scale bar is true along the parallel at the map's middle: Oslo and Helsinki, near
    60° north, as far apart on the page as the bar says; it was 23 % off (its scale at the equator's)."""
    svg = compile_svg(
        '#map(countries: ("Norway", "Sweden", "Finland"), cities: ("Oslo", "Helsinki"), projection: "equal-earth",'
        " scale: true, labels: false)"
    )
    (x1, y1), (x2, y2) = [
        (float(x), float(y))
        for x, y in re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\(([\d.]+) ([\d.]+)\)', svg)
    ][:2]
    per_km = math.hypot(x2 - x1, y2 - y1) / 787  # (Oslo to Helsinki, km)
    half = float(re.findall(r'<path fill="#000000"[^>]*d="M 0 0v 3h ([\d.]+)v', svg)[0])
    km = min((f * 10**n for n in range(1, 5) for f in (1, 2, 5)), key=lambda k: abs(math.log(2 * half / k / per_km)))
    assert abs(2 * half / km / per_km - 1) < 0.1


def _picked(*boxes: tuple[float, float, float, float], asked: str = "auto", moving: bool = False, zoomed: bool = False):
    """pick-projection on boxes (degrees: west, south, east, north), framed as frame-extent would
    frame them, a tenth around: (projection, family, pole). Pure: no atlas data read."""
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    asked = "auto" if asked == "auto" else f'"{asked}"'
    typst_boxes = "(" + "".join(f"({a} * s, {b} * s, {c} * s, {d} * s)," for a, b, c, d in boxes) + ")"
    return tuple(
        internals(
            "#let s = atlas-scale\n"
            f"#let k = calc.cos(({y0} + {y1}) / 2 * 1deg)\n"
            f"#let p = pick-projection({typst_boxes}, none, {asked}, {str(moving).lower()},"
            f" {'(0, 0, 1, 1)' if zoomed else 'none'}, s, k, ({x0} + {x1}) / 2 * s * k, ({y0} + {y1}) / 2 * s,"
            f" ({x1} - {x0}) * s * k * 1.2, ({y1} - {y0}) * s * 1.2)\n"
            "#metadata((p.projection, p.family, p.pole)) <found>"
        )
    )


@pytest.mark.parametrize(
    ("boxes", "options", "expected"),
    [
        # (a country: equirectangular)
        (((-5, 42, 8, 51),), {}, ("equirectangular", "equirectangular", None)),
        # (a large frame of the middle latitudes: Albers)
        (((-125, 25, -67, 49),), {}, ("albers", "curved", None)),
        # (a continent off them: Lambert)
        (((-18, -35, 52, 37),), {}, ("lambert", "curved", None)),
        # (the world: Equal Earth)
        (((-170, -50, 170, 75),), {}, ("equal-earth", "curved", None)),
        # (what reaches a pole: centred on it)
        (((-180, -90, 180, -60),), {}, ("azimuthal", "polar", "south")),
        # (with routes or flows, never centred on a pole by itself)
        (((-180, -90, 180, -60),), {"moving": True}, ("equirectangular", "equirectangular", None)),
        # (a zoom inset's own frame: never on a plane)
        (((-125, 25, -67, 49),), {"zoomed": True}, ("equirectangular", "equirectangular", None)),
        # (asked: Lambert on a country)
        (((-5, 42, 8, 51),), {"asked": "lambert"}, ("lambert", "curved", None)),
    ],
)
def test_projection_picked_from_what_is_shown(boxes, options, expected):
    """pick-projection, pure: each projection's own frame, what is asked, a pole, a zoom inset."""
    assert _picked(*boxes, **options) == expected


def test_a_way_cut_at_the_seam_each_piece_on_its_side():
    """seam-pieces, pure: a way across the meridian opposite its middle (Greenwich's: 180°) cut
    there, the first piece ending on the east edge, the next starting on the west one, at the
    same latitude; a way that doesn't cross it whole."""
    across, whole = internals(
        "#metadata((seam-pieces(((170, 10), (190, 20), (200, 30)), 0, 360),"
        " seam-pieces(((10, 10), (20, 20)), 0, 360))) <found>"
    )
    assert across == [[[170, 10], [180, 15]], [[-180, 15], [-170, 20], [-160, 30]]]
    assert whole == [[[10, 10], [20, 20]]]


def test_every_projection_typst_picks_is_one_the_plugin_reads():
    """Each projection a map may ask (read.typ's) or be given (pick-projection's: azimuthal
    centred on a pole) is one the geometry plugin reads: its config, as plugin.typ builds it,
    answered (a name it lacks refused, named)."""
    read = (FOLDERS[PRESENT] / "read.typ").read_text(encoding="utf-8")
    asked = re.search(r"if projection not in \(auto, ([^)]*)\)", read)
    frame = (FOLDERS[PRESENT] / "frame.typ").read_text(encoding="utf-8")
    picked = re.search(r"let \(projection, family\) = (.*?)\n  \(projection:", frame, re.S)
    assert asked and picked
    names = set(re.findall(r'"([a-z-]+)"', asked.group(1)))
    assert names < set(re.findall(r'\("([a-z-]+)", "', picked.group(1))) == names | {"azimuthal"}
    listed = "(" + "".join(f'"{name}", ' for name in sorted(names | {"azimuthal"})) + ")"
    found = internals(
        "#let flats(name) = cbor(geometry.project(cbor.encode(projection-config(name, 1, atlas-scale,\n"
        "  plane-of(name, 1, atlas-scale, 30, 60, 45, 10).consts)),\n"
        "  cbor.encode(((10 * atlas-scale, 45 * atlas-scale),))))\n"
        f"#metadata({listed}.map(flats)) <found>"
    )
    assert [len(flats) for flats in found] == [1] * 5, found
    with pytest.raises(Refused, match="config: projection: no projection mercator"):
        internals(
            '#let consts = plane-of("albers", 1, atlas-scale, 30, 60, 45, 10).consts\n'
            '#metadata(geometry.project(cbor.encode(projection-config("mercator", 1, atlas-scale, consts)),'
            " cbor.encode(((0, 0),)))) <found>"
        )
