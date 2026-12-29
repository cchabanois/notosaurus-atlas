"""France's free and occupied zones (tools/atlas_parts.py) on a map of 1940 to 1942, asked by their
names, and the demarcation line, a line `between` them."""

import sys
from pathlib import Path

import pytest
import shapely
from atlas_typst import Refused, compile_svg, internals

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_parts

BORDERS = "past-borders + (year: 1941)"
ZONES = '("zone libre, France", "zone occupée, France")'


def _land(name: str):
    """A state of 1941's land, as the map draws it, in degrees."""
    rings = internals(
        f"#let states = year-borders(1941, {BORDERS})\n"
        f'#metadata(states.at(country-code("{name}", states: () => states)).r.map(points-of)) <found>',
        past=True,
    )
    return shapely.union_all(
        [shapely.Polygon([(x / 100, y / 100) for x, y in r]).buffer(0) for r in rings if len(r) > 2]
    )


def test_the_towns_of_each_zone():
    """Towns on each side of the line, Gex between it and Switzerland occupied; Corsica free;
    Lille, under Brussels, and Strasbourg, the Reich's, in neither."""
    free, occupied = _land("zone libre, France"), _land("zone occupée, France")
    towns = {
        "free": ((3.43, 46.13), (4.83, 45.76), (1.44, 43.6), (1.26, 45.83), (-0.37, 43.3), (1.69, 46.81), (9.1, 42.2)),
        "occupied": (
            (2.35, 48.85),
            (-0.58, 44.84),
            (0.69, 47.39),
            (0.34, 46.58),
            (5.04, 47.32),
            (3.33, 46.57),
            (6.06, 46.33),
        ),
        "neither": ((3.06, 50.63), (7.75, 48.58)),
    }
    for zone, places in towns.items():
        for place in places:
            at = shapely.Point(place)
            assert (free.contains(at), occupied.contains(at)) == (zone == "free", zone == "occupied"), place


def test_the_zones_are_the_state_cut_in_two():
    """No land in both, none of the French State in Europe in neither."""
    free, occupied = _land("zone libre, France"), _land("zone occupée, France")
    state = _land("France").intersection(atlas_parts.METROPOLE)
    assert free.intersection(occupied).area < 1e-3
    assert state.symmetric_difference(free.union(occupied)).area < 0.02


def test_the_demarcation_line_between_them():
    """One line, from Spain to Switzerland, some 1,200 km."""
    runs = internals(
        f"#let states = year-borders(1941, {BORDERS})\n"
        "#let m = (past: true, year: 1941, about: (), among: (), lenient: false, states: () => states,"
        f" borders: () => {BORDERS})\n"
        f'#metadata(read-lines(m, ((name: "L", between: {ZONES}),)).at(0).map(l => l.at)) <found>',
        past=True,
    )
    lines = [shapely.LineString([(x * 0.77, y * 1.112) for x, y in r]) for r in runs]
    # (cut where the state's outline, simplified, meets it, near Gex: a run each side)
    line = shapely.union_all(lines)
    assert len(lines) <= 3 and 900 < line.length < 1300
    west, _, _, _ = line.bounds
    assert west / 77 == pytest.approx(-1.31, abs=0.1)
    for lon, lat in ((-1.31, 43.07), (2.1, 47.2), (5.97, 46.14)):  # Spain, Vierzon, Switzerland
        assert line.distance(shapely.Point(lon * 77, lat * 111.2)) < 8, (lon, lat)


def test_the_zones_only_while_they_existed():
    """The layer stands for 1940 to 1944, the free zone ended in November 1942: 1943 and 1944 say
    when it was, wherever it is asked; France itself drawn in every one of these years."""
    for year in (1940, 1941, 1942):
        assert "<svg" in compile_svg(f"#map(year: {year}, countries: {ZONES})", past=True)
    for year in (1943, 1944):
        assert "<svg" in compile_svg(f'#map(year: {year}, countries: "France")', past=True)
        for asked in (
            'countries: "zone libre, France"',
            'countries: "France", groups: ((legend: "Z", countries: "zone libre, France"),)',
            f'countries: "France", lines: (name: "L", between: {ZONES})',
        ):
            with pytest.raises(
                Refused, match=f'in {year} in the atlas: it has "Zone libre, France", from 1940 to 1942'
            ):
                compile_svg(f"#map(year: {year}, {asked})", past=True)
    with pytest.raises(Refused, match='no state called "zone libre, France" in 1939'):
        compile_svg('#map(year: 1939, countries: "zone libre, France")', past=True)


def test_the_zones_drawn_only_when_asked():
    """France asked in 1941: one land, no zone named, none in its empire's lands."""
    asked = compile_svg('#map(year: 1941, countries: "France", labels: (countries: true))', past=True)
    assert asked == compile_svg('#map(year: 1943, countries: "France", labels: (countries: true))', past=True)
    names = internals(
        f"#let states = year-borders(1941, {BORDERS})\n"
        '#let g = read-groups((legend: "E", empire: "France"), states: () => states, year: 1941,'
        f" history: {BORDERS})\n#metadata(g.at(0).first().names) <found>",
        past=True,
    )
    assert names and not any("zone" in name.lower() for name in names)


def test_a_zone_asked_with_its_country_written_alone():
    """Other countries were occupied in 1941: "Zone occupée" alone refused, the name to ask said;
    the map writes the zone's name without its country, in the page's language."""
    for name in ("Zone occupée", "Besetzte Zone"):
        with pytest.raises(Refused, match=f'"{name}" in 1941 in the atlas: it has "{name}, .+", its country said'):
            compile_svg(f'#map(year: 1941, countries: "{name}")', past=True)
    written = internals(
        f"#let states = year-borders(1941, {BORDERS})\n"
        '#let c = states.at(country-code("Zone occupée, France", states: () => states))\n'
        '#metadata(("fr", "de").map(l => label-of("Zone occupée, France", c, l))) <found>',
        past=True,
    )
    assert written == ["Zone occupée", "Besetzte Zone"]


@pytest.mark.parametrize("zone", ["free", "occupied"])
def test_the_zones_found_in_the_six_languages(zone):
    in_languages, others = atlas_parts.ZONES[zone]
    france = atlas_parts.FRANCE
    asked = ", ".join(f'"{n}, {france[i % 6]}"' for i, n in enumerate((*in_languages.values(), *others)))
    codes = internals(
        f"#let states = year-borders(1941, {BORDERS})\n"
        f"#metadata(({asked}).map(n => country-code(n, states: () => states))) <found>",
        past=True,
    )
    assert len(in_languages) == 6 and set(codes) == {f"1942-{zone}-zone"}
