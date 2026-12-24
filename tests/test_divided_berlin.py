"""Divided Berlin (tools/atlas_parts.py): West Berlin and East Berlin on a map of 1949 to 1989's
layers, asked by their names, and the Wall, a line `between` them and East Germany."""

import sys
from pathlib import Path

import pytest
import shapely
from atlas_typst import Refused, compile_svg, internals

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_parts

BORDERS = "past-borders + (year: 1985)"
BERLINS = 'countries: ("West Berlin", "East Berlin")'


def _km(points) -> list[tuple[float, float]]:
    """Points in the atlas's units, in kilometres (at Berlin's latitude)."""
    return [(x * 0.678, y * 1.112) for x, y in points]


def _state(name: str) -> list[shapely.Polygon]:
    """A state of 1985's rings, as the map draws them."""
    rings = internals(
        f"#let states = year-borders(1985, {BORDERS})\n"
        f'#metadata(states.at(country-code("{name}", states: () => states)).r.map(points-of)) <found>',
        past=True,
    )
    return [shapely.Polygon(_km(r)) for r in rings]


def _wall(asked: str) -> list[shapely.LineString]:
    """The runs of the border a line `between` places follows in 1985, as read."""
    runs = internals(
        f"#let states = year-borders(1985, {BORDERS})\n"
        "#let m = (past: true, year: 1985, about: (), among: (), lenient: false, states: () => states,"
        f" borders: () => {BORDERS})\n"
        f'#metadata(read-lines(m, ((name: "L", between: {asked}),)).at(0).map(l => l.at)) <found>',
        past=True,
    )
    return [shapely.LineString(_km(r)) for r in runs]


def test_the_two_berlins_side_by_side():
    """West Berlin some 480 km², East Berlin some 400, meeting along a line, never over each
    other; West Berlin's ring West Germany's own there, once."""
    (west,), (east,) = _state("West Berlin"), _state("East Berlin")
    assert 470 < west.area < 490 and 390 < east.area < 415
    assert west.intersection(east).area < 0.01
    assert sum(ring.equals(west) for ring in _state("West Germany")) == 1
    assert sum(ring.intersects(west) for ring in _state("West Germany")) == 1


def test_the_wall_goes_round_west_berlin():
    """Between West Berlin and East Germany (a state holds no holes): all round West Berlin, one
    closed line; between the two Berlins, the part through the city alone, the same border."""
    (west,), (east,) = _state("West Berlin"), _state("East Berlin")
    (round_it,) = _wall('("West Berlin", "East Germany")')
    assert round_it.is_closed and round_it.length == pytest.approx(west.exterior.length)
    (back,) = _wall('("East Germany", "West Berlin")')
    assert back.length == pytest.approx(round_it.length)
    (through,) = _wall('("West Berlin", "East Berlin")')
    assert 30 < through.length < 50
    assert through.difference(west.exterior.buffer(0.001)).is_empty
    assert through.difference(east.exterior.buffer(0.001)).is_empty


@pytest.mark.parametrize("sides", ['("West Berlin", "West Germany")', '("East Berlin", "East Germany")'])
def test_no_border_with_the_state_a_part_is_of(sides):
    with pytest.raises(Refused, match="share no border in 1985"):
        compile_svg(f"#map(year: 1985, {BERLINS}, lines: (between: {sides}))", past=True)


def test_a_map_of_berlin_as_close_as_the_city():
    """The two Berlins shown, or a frame on them: the map as wide as the city, never the four
    degrees round a small country."""

    def frame(shown: str, asked: str) -> list[float]:
        return internals(
            f"#let states = year-borders(1985, {BORDERS})\n"
            f"#let codes = {shown}.map(n => country-code(n, states: () => states))\n"
            "#let m = (past: true, lenient: false, about: codes, shown: codes, grouped: (), areas: (), towns: (),"
            " sets: (), group-areas: (), zone-sets: (), zone-areas: (), zone-towns: (), traced: (), trips: (),"
            " arrows: (), lines: (), lands: (), seas: (), s: atlas-scale, states: () => states, moving: false,"
            " left-out: ())\n"
            f"#let m = m + frame-boxes(m, {asked})\n#let e = frame-extent(m, 4)\n"
            "#metadata((e.w / atlas-scale, e.h / atlas-scale)) <found>",
            past=True,
        )

    both = '("West Berlin", "East Berlin")'
    assert max(frame(both, "none")) < 0.7
    assert frame('("West Germany",)', both) == frame(both, "none")
    assert min(frame('("West Berlin", "East Germany")', "none")) > 3


def test_the_berlins_drawn_only_when_asked():
    """A map of 1985 that asks neither: neither drawn nor named, nor in an empire's lands."""
    svg = compile_svg('#map(year: 1985, frame: "East Germany", labels: (countries: true))', past=True)
    assert "<svg" in svg
    drawn = internals(
        f"#let states = year-borders(1985, {BORDERS})\n"
        '#let g = read-groups((legend: "E", empire: "West Germany"), states: () => states, year: 1985,'
        f" history: {BORDERS})\n#metadata(g.at(0).first().names) <found>",
        past=True,
    )
    assert not any("Berlin" in name for name in drawn)


@pytest.mark.parametrize("side", ["west", "east"])
def test_the_berlins_found_in_the_six_languages(side):
    names = list(atlas_parts.NAMES[side][0].values())
    asked = ", ".join(f'"{n}"' for n in names)
    codes = internals(
        f"#let states = year-borders(1985, {BORDERS})\n"
        f"#metadata(({asked}).map(n => country-code(n, states: () => states))) <found>",
        past=True,
    )
    assert len(names) == 6 and set(codes) == {f"1985-{side}-berlin"}


def test_the_berlins_only_while_germany_was_divided():
    """1949 to 1989's layers have them; 1946's and 1990's say so, today's the years that do."""
    for year in (1949, 1961, 1989):
        assert "<svg" in compile_svg(f"#map(year: {year}, {BERLINS})", past=True)
    for year in (1946, 1990):
        with pytest.raises(Refused, match=f'no state called "West Berlin" in {year}'):
            compile_svg(f"#map(year: {year}, {BERLINS})", past=True)
    with pytest.raises(Refused, match=r"a state of the past in the atlas.*1950.*1985"):
        compile_svg(f"#map({BERLINS})", past=True)
