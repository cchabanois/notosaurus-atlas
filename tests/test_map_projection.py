"""notosaurus-atlas: a map's projection: equirectangular as ever on a country or a region, an
Albers equal-area conic on a large frame of the middle latitudes (Russia, Canada, the United
States, Europe), Equal Earth on the world, `projection` asking one."""

import math
import re

import pytest
from atlas_typst import Refused, compile_svg, internals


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
        f" h: ({y1} - {y0}) * s * 1.2, moving: false, projection-asked: {asked}, states: () => atlas.countries,"
        " borders: () => none, shown: (), grouped: (), year: none)\n"
        "#let p = map-projection(m, 300pt, 250pt)\n"
        "#let on(q) = (p.flat)((q.at(0) * s, q.at(1) * s))\n"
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
