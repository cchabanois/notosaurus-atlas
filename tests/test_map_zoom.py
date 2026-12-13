"""notosaurus-atlas: zoom insets: marks too close to be told apart (a city's dot, a peak's ▲, an
icon) enlarged in an inset under the map, their names there, their area a rectangle on the
map; asked, forbidden, beside the far lands' insets; every mark seen (atlas_typst: how a map is
drawn here)."""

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
