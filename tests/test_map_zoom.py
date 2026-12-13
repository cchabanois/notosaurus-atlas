"""notosaurus-atlas: zoom insets: marks too close to be told apart (a city's dot, a peak's ▲, an
icon) enlarged in an inset, titled, its regions' borders and rivers drawn, in a corner of the map
or under it, their names there, their area a rectangle on the map; asked, forbidden, beside the
far lands' insets; every mark seen (atlas_typst: how a map is drawn here)."""

import itertools
import math
import re

import pytest
from atlas_typst import Refused, compile_svg
from map_helpers import _apart, _labels, _letters, _marks

ITALY = (
    '#set text(lang: "fr")\n#map(countries: ("Italie",), reliefs: ("Vésuve", "Etna"),'
    ' cities: ("Naples", "Rome", "Pompéi"){})'
)
HUBS = (
    '#set text(lang: "fr")\n#map(countries: ("France",), cities: ("Paris", "Roissy", "La Défense", "Rungis",'
    ' "Fos-sur-Mer", "Le Havre", "Sophia Antipolis", "Toulouse"{}){})'
)
PLAIN = '#map(countries: "France", cities: ("Paris", "Lyon", "Marseille", "Bordeaux"){})'


def _zooms(svg: str) -> int:
    """How many zoom insets' areas the map outlines (a rectangle each, draw-marks')."""
    return len(re.findall(r'<path fill="none" stroke="#3c3c3c" stroke-width="0.8"', svg))


def _insets(svg: str) -> int:
    """How many insets are framed under the map, the far lands' and the zooms'."""
    return len(re.findall(r'stroke="#6e6e6e" stroke-width="0.5"', svg))


def _written(svg: str, words: str) -> bool:
    """Whether the map writes `words` as an inset's title (7.5pt, bold): its glyphs one after the
    other, as a document of them alone draws them."""
    glyphs = lambda svg: re.findall(r'<use xlink:href="#(g[0-9A-F]+)"(?![^>]*stroke=)', svg)  # noqa: E731
    title, drawn = glyphs(compile_svg(f'#text(7.5pt, weight: "bold", "{words}")')), glyphs(svg)
    return any(drawn[i : i + len(title)] == title for i in range(len(drawn)))


def _height(svg: str) -> float:
    return float(re.search(r'height="([\d.]+)pt"', svg).group(1))


def _seen(marks: list[tuple[float, float, float]]) -> bool:
    """No mark's centre within another mark: each seen."""
    return all(math.dist(a[:2], b[:2]) > max(a[2], b[2]) for a, b in itertools.combinations(marks, 2))


def test_every_mark_seen_a_volcano_beside_the_towns_on_it():
    """Italy with Vesuvius, Naples and Pompeii (a lesson's): Vesuvius's ▲ was under Naples's and
    Pompeii's dots, its name alone showing. The three in a zoom inset, apart; every mark of the
    map drawn once, none's centre within another; their names apart, letters and all."""
    svg = compile_svg(ITALY.format(""))
    marks = _marks(svg)
    assert len(marks) == 5 and _seen(marks)
    assert _zooms(svg) == 1 and _insets(svg) == 1
    assert len(_labels(svg)) == 5 and _apart(_letters(svg))


def test_a_zoom_inset_says_what_it_shows():
    """An inset's title, as a far land's: the smallest region holding its places, in the map's
    language, one whose name is none of theirs (Naples's province is « Naples »: « Campanie »;
    Paris's four in « Île-de-France », over four départements); none holding them all (Brazzaville
    and Kinshasa, two countries), its most populated town's name."""
    assert _written(compile_svg(ITALY.format("")), "Campanie")
    assert _written(compile_svg(ITALY.replace('lang: "fr"', 'lang: "en"').format("")), "Campania")
    assert _written(compile_svg(HUBS.format("", "")), "Île-de-France")
    assert _written(compile_svg('#map(countries: ("COD", "COG"), cities: ("Brazzaville", "Kinshasa"))'), "Kinshasa")


def test_a_zoom_inset_draws_what_orients_a_reader():
    """The land of an inset was empty white: its regions' borders (thin, grey) and the atlas's
    rivers crossing it (the Seine and the Marne at Paris, pale) drawn under its places, none
    asked; the map without the zoom draws neither."""
    svg, flat = compile_svg(HUBS.format("", "")), compile_svg(HUBS.format("", ", zoom: false"))
    for drawn in ('stroke="#aaaaaa" stroke-width="0.4"', 'stroke="#8db8e0"'):
        assert drawn in svg and drawn not in flat


def test_a_zoom_inset_in_a_corner_that_hides_nothing():
    """Japan with Tokyo and Yokohama: the inset in a corner of the map over the sea and the land
    around (none of Japan's, no name, no mark), the map no taller; Italy's corners all hold its
    land or its names: the inset under it, as small as a corner's (half the map's width)."""
    japan = '#map(countries: "Japan", cities: ("Tokyo", "Yokohama", "Osaka", "Sapporo"){})'
    svg = compile_svg(japan.format(""))
    assert _zooms(svg) == 1 and _height(svg) == _height(compile_svg(japan.format(", zoom: false")))
    assert _seen(_marks(svg)) and _apart(_letters(svg))
    assert _height(compile_svg(ITALY.format(""))) > _height(compile_svg(ITALY.format(", zoom: false")))


def test_crowded_places_in_a_zoom_inset_beside_the_far_lands():
    """France with Paris, Roissy, La Défense and Rungis (a lesson's hubs): their dots covered
    one another, their names crowded. One zoom inset of the four, under the map beside French
    Guiana's (Kourou asked), each dot and name there once, none on another; the map as high
    as with Kourou's inset alone and the zoom's in its row."""
    svg = compile_svg(HUBS.format(', "Kourou"', ""))
    assert _zooms(svg) == 1 and _insets(svg) == 2
    marks = _marks(svg)
    assert len(marks) == 9 and _seen(marks)
    assert len(_labels(svg)) == 9 and _apart(_letters(svg))
    without = compile_svg(HUBS.format(', "Kourou"', ", zoom: false"))
    assert _zooms(without) == 0 and _insets(without) == 1
    assert _height(svg) == pytest.approx(_height(without), abs=8)


def test_no_zoom_where_no_marks_crowd():
    """A map whose marks are apart (France's four largest cities): no zoom, the same map as
    `zoom: false`, as before zoom insets."""
    svg = compile_svg(PLAIN.format(""))
    assert _zooms(svg) == 0 and svg == compile_svg(PLAIN.format(", zoom: false"))


def test_zoom_false_leaves_the_marks_where_they_are_the_larger_under_the_smaller():
    """`zoom: false`: no inset, every mark on the map, the dots over the ▲ (the larger marks
    drawn under the smaller: a dot beside a ▲ hides its edge, never the ▲ its centre)."""
    svg = compile_svg(ITALY.format(", zoom: false"))
    assert _zooms(svg) == 0 and _insets(svg) == 0 and len(_marks(svg)) == 5
    order = [m.group(1) for m in re.finditer(r'<path fill="(#d62f2f|#c8381e)"[^>]*stroke="#ffffff"', svg)]
    assert order.index("#d62f2f") > max(i for i, fill in enumerate(order) if fill == "#c8381e")


def test_a_zoom_asked_on_places_named():
    """`zoom: "Paris"` on a map whose marks are apart: an inset of Paris (and the marks crowding
    it: none), its name written there alone; `zoom: ("Versailles", "Chartres")`, an inset of the
    two, whatever their distance (apart on the map)."""
    asked = compile_svg(PLAIN.format(', zoom: "Paris"'))
    plain = compile_svg(PLAIN.format(""))
    assert _zooms(asked) == 1 and _insets(asked) == 1 and _height(asked) > _height(plain)
    assert len(_labels(asked)) == len(_labels(plain)) == 4
    two = '#map(countries: "France", cities: ("Versailles", "Chartres", "Lyon"){})'
    assert _zooms(compile_svg(two.format(""))) == 0
    asked = compile_svg(two.format(', zoom: ("Versailles", "Chartres")'))
    assert _zooms(asked) == 1 and len(_marks(asked)) == 3


def test_a_points_icon_zoomed_stays_in_the_legend():
    """Points with icons crowded (Versailles's castle and Chartres's cathedral beside it): in a
    zoom inset, each icon kept in the map's legend (the inset has none)."""
    body = (
        '#map(countries: "France", points: ((at: "Versailles", icon: "castle", legend: "Castle"),'
        ' (at: "Chartres", icon: "religious-christian", legend: "Cathedral"),'
        ' (at: "Lyon", icon: "castle", legend: "Castle")){})'
    )
    zoomed, flat = compile_svg(body.format("")), compile_svg(body.format(", zoom: false"))
    assert _zooms(zoomed) == 1 and _zooms(flat) == 0
    # (three icons on the map, its inset's or its own, two in the legend: the cathedral's too)
    assert zoomed.count("<image") == flat.count("<image") == 5


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ('zoom: "Lille"', r'zoom names places the map marks .*"Lille" is none of "Paris" or "Lyon"'),
        ("zoom: true", r"zoom is auto .*, false \(none\) or the places of one"),
        ("zoom: ()", r"zoom is auto"),
        (
            'zoom: "Paris", routes: ((legend: "R", places: ("Paris", "Lyon"), by: "land"),)',
            r"a zoom inset enlarges a map's cities",
        ),
    ],
)
def test_a_zoom_asked_wrong_said(asked, said):
    with pytest.raises(Refused, match=said):
        compile_svg(f'#map(countries: "France", cities: ("Paris", "Lyon"), {asked})')
