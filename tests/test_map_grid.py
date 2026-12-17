"""notosaurus-atlas: a map's grid (grid: true or a step): its meridians and parallels at a
step, each labelled in degrees on the map's edges, its hemisphere's letter in the map's language,
to read a place's latitude and longitude (atlas_typst: how a map is drawn here)."""

import re

import pytest
from atlas_typst import Refused, compile_svg, internals
from map_helpers import _apart, _labels


def _lines(svg: str) -> tuple[int, int]:
    """The grid's lines: its parallels (across the page) and meridians (down it), thin and grey."""
    drawn = re.findall(r'stroke="#828282"[^>]*d="M 0 0([hv]) ', svg)
    return drawn.count("h"), drawn.count("v")


def _size(svg: str) -> tuple[float, float]:
    found = re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', svg)
    assert found, svg[:200]
    return float(found.group(1)), float(found.group(2))


def test_a_grid_drawn_at_a_step_chosen_for_the_map_or_given():
    """grid: true draws meridians and parallels at the step of 1, 2, 5, 10, 15, 20 or 30° that
    puts 10 lines or fewer across the map (France's every 2°, the world's every 30°); a step
    given, at that step; the map, its labels around it, no larger than without (8 cm × 7 cm);
    none without it."""
    france = '#map(countries: "France", cities: ("Paris", "Brest", "Strasbourg", "Marseille")'
    plain, auto = compile_svg(france + ")"), compile_svg(france + ", grid: true)")
    assert _lines(plain) == (0, 0)
    assert auto == compile_svg(france + ", grid: 2)") != compile_svg(france + ", grid: 5)")
    across, down = _lines(auto)
    assert 4 <= across <= 10 and 4 <= down <= 10, (across, down)
    width, height = _size(auto)
    assert width <= 8 / 2.54 * 72 + 12 and height <= 7 / 2.54 * 72 + 12, (width, height)
    # (the names placed apart as ever; the labels outside the frame)
    assert _apart(_labels(auto))
    # (the world equirectangular: its lines straight, counted; on Equal Earth, test_map_projection's)
    world = '#map(countries: ("Brazil", "Russia", "Australia", "Canada"), labels: false, projection: "equirectangular"'
    assert compile_svg(world + ", grid: true)") == compile_svg(world + ", grid: 30)")
    across, down = _lines(compile_svg(world + ", grid: 30)"))
    assert across == 5 and down >= 11, (across, down)  # 60° S to 60° N; round the world


def test_the_degrees_written_with_the_map_languages_letters():
    """Each line's degrees, its hemisphere's letter in the map's language: West O in French,
    Spanish and Italian, W in English and German, East O in German, L (leste) in Portuguese;
    0° and 180° without one, a longitude past the 180th meridian as the other side writes it
    (190° E: 170° W), a decimal comma where the language writes one; the map's labels so."""
    found = internals(
        '#context [#metadata(("fr", "en", "de", "es", "it", "pt", none).map(lang => (-5, 5, 0, 180, 190).map(v =>'
        ' degrees(v, "lon", lang)) + (47.5, -23).map(v => degrees(v, "lat", lang)))) <found>]\n'
    )
    nbsp = " "
    written = [[t.replace(nbsp, " ") for t in row] for row in found]
    assert written == [
        ["5° O", "5° E", "0°", "180°", "170° O", "47,5° N", "23° S"],
        ["5° W", "5° E", "0°", "180°", "170° W", "47.5° N", "23° S"],
        ["5° W", "5° O", "0°", "180°", "170° W", "47,5° N", "23° S"],
        ["5° O", "5° E", "0°", "180°", "170° O", "47,5° N", "23° S"],
        ["5° O", "5° E", "0°", "180°", "170° O", "47,5° N", "23° S"],
        ["5° O", "5° L", "0°", "180°", "170° O", "47,5° N", "23° S"],
        ["5° W", "5° E", "0°", "180°", "170° W", "47.5° N", "23° S"],
    ]
    france = '#map(countries: "France", grid: true, lang: '
    assert compile_svg(france + '"fr")') != compile_svg(france + '"en")') != compile_svg(france + '"de")')


def test_a_grid_with_the_parallels_and_around_a_pole():
    """With parallels: true, the grid's lines under the equator and the tropics named (the
    equator its own, dashed, not the grid's too); centred on a pole, its parallels circles round
    it and its meridians rays from it, labelled apart from the names; with the scale, the north
    arrow and the locator; an inset's far land without one."""
    # (Brazil equirectangular: its grid's lines counted straight, Lambert's its own test)
    brazil = '#map(countries: "Brazil", labels: false, projection: "equirectangular", grid: 10'
    alone, both = compile_svg(brazil + ")"), compile_svg(brazil + ", parallels: true)")
    assert alone != both and _lines(both)[0] == _lines(alone)[0] - 1
    arctic = '#map(pole: "north", countries: ("Greenland", "Iceland", "Norway"), cities: ("Reykjavík", "Nuuk")'
    polar = compile_svg(arctic + ", grid: true, parallels: true)")
    assert len(re.findall(r'stroke="#828282"[^>]*d="M 0 0m', polar)) >= 3  # its parallels' circles
    assert _lines(compile_svg(arctic + ")")) == (0, 0) and polar != compile_svg(arctic + ", parallels: true)")
    assert _apart(_labels(polar))
    compile_svg('#map(countries: "Italy", grid: true, scale: true, north: true, locator: true)')
    overseas = '#map(countries: ("France", "Guadeloupe"), grid: true)'
    assert _lines(compile_svg(overseas)) == _lines(compile_svg('#map(countries: "France", grid: true)'))


@pytest.mark.parametrize(
    ("grid", "said"),
    [
        ('"10"', "grid is true"),
        ("0", "grid is true"),
        ("120", "grid is true"),
        ("auto", "grid is true"),
    ],
)
def test_a_grid_wrongly_asked_said(grid, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: "France", grid: {grid})')


def test_a_grid_too_fine_for_the_map_said():
    """A step drawing more than 100 lines across the map refused, the step it takes said."""
    with pytest.raises(Refused, match=r"grid: 0\.5 draws \d+ lines across this map: a step of \d+° or more"):
        compile_svg('#map(countries: ("Brazil", "Russia"), grid: 0.5)')
