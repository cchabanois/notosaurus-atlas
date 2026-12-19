"""notosaurus-atlas: zoom insets: marks too close to be told apart (a city's dot, a peak's ▲, an
icon) enlarged in an inset, titled, its regions' borders and rivers drawn, in a corner of the map
or under it, their names there, their area a rectangle on the map; asked, forbidden, beside the
far lands' insets; every mark seen (atlas_typst: how a map is drawn here)."""

import itertools
import math
import re

import pytest
from atlas_typst import Refused, compile_svg
from map_helpers import _apart, _height, _labels, _letters, _marks, _placed, _point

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
    return len(re.findall(r'<path fill="none" stroke="#3c3c3c" stroke-width="0.7"', svg))


def _insets(svg: str) -> int:
    """How many insets are framed, the far lands' and the zooms' (in the zooms' rectangles' ink)."""
    zoomed = re.findall(r'<path fill="#ffffff"[^>]*stroke="#3c3c3c" stroke-width="0.7"', svg)
    return len(re.findall(r'stroke="#6e6e6e" stroke-width="0.5"', svg)) + len(zoomed)


def _written(svg: str, words: str, style: str = '7.5pt, weight: "bold"') -> bool:
    """Whether the map writes `words` in `style` (an inset's title's by default): its glyphs one
    after the other, as a document of them alone draws them."""
    glyphs = lambda svg: re.findall(r'<use xlink:href="#(g[0-9A-F]+)"(?![^>]*stroke=)', svg)  # noqa: E731
    title, drawn = glyphs(compile_svg(f'#text({style}, "{words}")')), glyphs(svg)
    return any(drawn[i : i + len(title)] == title for i in range(len(drawn)))


def _frames(svg: str) -> list[tuple[float, float, float, float]]:
    """The zooms' rectangles on the page: x, y, width, height."""
    found = []
    for element, (*_, e, f) in _placed(svg):
        if (
            element.get("fill") == "none"
            and element.get("stroke") == "#3c3c3c"
            and element.get("stroke-width") == "0.7"
        ):
            h, w = (float(v) for v in re.match(r"M 0 0v ([\d.]+)h ([\d.]+)v", element.get("d")).groups())
            found.append((e, f, w, h))
    return found


def _seen(marks: list[tuple[float, float, float]]) -> bool:
    """No mark's centre within another mark: each seen."""
    return all(math.dist(a[:2], b[:2]) > max(a[2], b[2]) for a, b in itertools.combinations(marks, 2))


def test_every_mark_seen_a_volcano_beside_the_towns_on_it():
    """Italy with Vesuvius, Naples and Pompeii (a lesson's): Vesuvius's ▲ was under Naples's and
    Pompeii's dots, its name alone showing. The three in a zoom inset, apart; every mark of the
    map drawn once (Naples, its main place, in its rectangle on the map too), none's centre within
    another; their names apart, letters and all, the inset's letter « A » among them."""
    svg = compile_svg(ITALY.format(""))
    marks = _marks(svg)
    assert len(marks) == 6 and _seen(marks)
    assert _zooms(svg) == 1 and _insets(svg) == 1
    assert len(_labels(svg)) == 7 and _apart(_letters(svg))


def test_a_zoom_inset_says_what_it_shows():
    """An inset's title, as a far land's: the smallest region holding its places, in the map's
    language, one whose name is none of theirs (Naples's province is « Naples »: « Campanie »;
    Paris's four in « Île-de-France », over four départements); none holding them all (Brazzaville
    and Kinshasa, two countries), its most populated town's name."""
    assert _written(compile_svg(ITALY.format("")), "A · Campanie")
    assert _written(compile_svg(ITALY.replace('lang: "fr"', 'lang: "en"').format("")), "A · Campania")
    assert _written(compile_svg(HUBS.format("", "")), "A · Île-de-France")
    congo = compile_svg('#map(countries: ("COD", "COG"), cities: ("Brazzaville", "Kinshasa"))')
    assert _written(congo, "A · Kinshasa")


def test_a_zoom_linked_to_its_rectangle_by_a_letter_its_frame_in_its_proportions():
    """The inset's letter beside its rectangle on the map too (bold, placed as a name), its
    rectangle the inset's extent in its proportions (Naples's, too small to see, grown whole),
    one ink for both; the main place's dot kept in it (Paris never gone from France's map, Naples
    from Italy's), the others in the inset alone; how much it enlarges in its corner (×N)."""
    letter = re.findall(r'#(g[0-9A-F]+)"', compile_svg('#text(8pt, weight: "bold", "A")'))[0]
    drawn = lambda svg: len(re.findall(rf'<use xlink:href="#{letter}"(?![^>]*stroke=)', svg))  # noqa: E731
    for body in (HUBS.format("", "{}"), ITALY):
        svg, flat = compile_svg(body.format("")), compile_svg(body.format(", zoom: false"))
        # (its letter beside the rectangle, 8pt: one « A » more; the title's, test_a_zoom_inset_says_what_it_shows)
        assert drawn(svg) == drawn(flat) + 1
        ((x, y, w, h),) = _frames(svg)
        water = re.findall(r'fill="#e8f1f8"[^>]*d="M 0 0v ([\d.]+)h ([\d.]+)v', svg)
        ih, iw = (float(v) for v in water[1])
        assert w / h == pytest.approx(iw / ih, rel=0.01)
        assert len([1 for mx, my, _ in _marks(svg) if x < mx < x + w and y < my < y + h]) == 1
        assert _written(svg, "×", "7pt, fill: luma(90)") and not _written(flat, "×", "7pt, fill: luma(90)")


def test_a_zoom_inset_has_its_own_scale_bar():
    """`scale: true`: a scale bar under the map, and one in the inset, in its own kilometres."""
    bars = lambda svg: len(re.findall(r'<path fill="#000000"[^>]*stroke="#000000"', svg))  # noqa: E731
    assert bars(compile_svg(HUBS.format("", ", scale: true"))) == 2
    assert bars(compile_svg(HUBS.format("", ", scale: true, zoom: false"))) == 1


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
    # (two thin lines from its rectangle to it, in a corner only)
    leads = lambda svg: len(re.findall(r'stroke="#3c3c3c" stroke-width="0.4"', svg))  # noqa: E731
    italy = compile_svg(ITALY.format(""))
    assert leads(svg) == 2 and leads(italy) == 0
    assert _height(italy) > _height(compile_svg(ITALY.format(", zoom: false")))


def test_crowded_places_in_a_zoom_inset_beside_the_far_lands():
    """France with Paris, Roissy, La Défense and Rungis (a lesson's hubs): their dots covered
    one another, their names crowded. One zoom inset of the four, under the map beside French
    Guiana's (Kourou asked), each dot and name there once, none on another; the map as high
    as with Kourou's inset alone and the zoom's in its row."""
    svg = compile_svg(HUBS.format(', "Kourou"', ""))
    assert _zooms(svg) == 1 and _insets(svg) == 2
    marks = _marks(svg)
    assert len(marks) == 10 and _seen(marks)  # (Paris on the map and in the inset)
    assert len(_labels(svg)) == 11 and _apart(_letters(svg))  # (and the letter)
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
    assert len(_labels(asked)) == len(_labels(plain)) + 2 == 6  # (Paris in both, the letter)
    two = '#map(countries: "France", cities: ("Versailles", "Chartres", "Lyon"){})'
    assert _zooms(compile_svg(two.format(""))) == 0
    asked = compile_svg(two.format(', zoom: ("Versailles", "Chartres")'))
    assert _zooms(asked) == 1 and len(_marks(asked)) == 4  # (the main one in both)


def test_a_zoom_asked_on_a_point_by_its_name():
    """A point by its coordinates is a place the map marks, by its `name`: `zoom: "Camp"` an
    inset of it, as the manual says and a zoom's refusal lists it."""
    body = '#map(countries: "France", cities: ("Lyon",), points: ((at: (48.85, 2.35), name: "Camp"),){})'
    assert _zooms(compile_svg(body.format(""))) == 0
    assert _zooms(compile_svg(body.format(', zoom: "Camp"'))) == 1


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
    # (three icons on the map, its inset's or its own, the main one's in both, two in the
    # legend: the cathedral's too)
    assert zoomed.count("<image") == flat.count("<image") + 1 == 6


def test_a_zoom_on_a_map_with_its_grid():
    """France's hubs with `grid: true`: the grid's lines, frame and degrees, and the zoom (its
    rectangle and letter on the map, its inset under it, no grid of its own); every name of the
    map within the grid's frame, its degrees outside it: none on another, the letter neither."""
    svg = compile_svg(HUBS.format("", ", grid: true"))
    assert _zooms(svg) == 1 and _insets(svg) == 1 and 'stroke="#828282"' in svg
    frames = []
    for element, (*_, e, f) in _placed(svg):
        if (
            element.get("fill") == "none"
            and element.get("stroke") == "#000000"
            and element.get("stroke-width") == "0.6"
        ):
            found = re.match(r"M 0 0v ([\d.]+)h ([\d.]+)v", element.get("d", ""))
            if found:
                frames.append((e, f, float(found.group(2)), float(found.group(1))))
    ((x, y, w, h),) = frames  # (the main map's alone: the inset has no grid)
    letters = _letters(svg)
    assert _apart(letters)
    # (each name within the frame, or under its degrees, in the inset)
    for lx, ly, lw, lh in letters:
        assert (x <= lx and lx + lw <= x + w and y <= ly and ly + lh <= y + h) or ly > y + h + 12, (lx, ly)


CHILE = '#map(countries: "Chile", cities: ("Valparaíso", "Viña del Mar", "Punta Arenas"){})'


def test_places_too_close_even_at_the_most_an_inset_enlarges_are_one_agglomeration():
    """Valparaíso and Viña del Mar on Chile's map: an inset ×120 told them apart, finer than the
    atlas's data reads (1:10m Natural Earth: its coast off the towns). An inset enlarges ×20 at
    most, never finer than 1:2,000,000: none here; the two one agglomeration, the most populated's
    dot, both names written after it, every mark seen. An inset asked of them is refused, said;
    lenient, left out."""
    svg = compile_svg(CHILE.format(""))
    assert _zooms(svg) == 0 and _insets(svg) == 0
    marks = _marks(svg)
    assert len(marks) == 2 and _seen(marks)
    assert _written(svg, "Valparaíso – Viña del Mar", "8pt") and _apart(_letters(svg))
    # (the limit said as it is: an inset's ×20 here, Chile's map small; the data's 1:2,000,000 on a
    # map of a larger scale; it blamed the data whichever)
    with pytest.raises(Refused, match=r"too close to be told apart at ×20, the most an inset enlarges a map:"):
        compile_svg(CHILE.format(', zoom: ("Valparaíso", "Viña del Mar")'))
    assert compile_svg(CHILE.format(', zoom: "Valparaíso", lenient: true')) == compile_svg(
        CHILE.format(", zoom: false, lenient: true")
    )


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


def test_a_zoom_inset_on_a_curved_plane_keeps_the_places_proportions():
    """A zoom inset on a conic's plane (Europe's, Albers) draws its places as an equirectangular
    map does, its longitudes shortened at their own latitude: Versailles from Paris across as
    many times its distance up as the atlas's points give it (some 2.4). Its shortening taken
    from the plane's, 1, the inset was stretched east-west half again (3.7)."""
    svg = compile_svg('#map(countries: "Europe", cities: ("Paris", "Versailles", "Saint-Denis"))')
    dots = [tuple(map(float, t.split())) for t in re.findall(r'<path fill="#d62f2f"[^>]*translate\(([^)]*)\)', svg)]
    # (the inset's two marks, after the map's: Paris with Saint-Denis, one agglomeration, and Versailles)
    (ax, ay), (bx, by) = dots[-2:]
    (px, py), (vx, vy) = _point("Paris"), _point("Versailles")
    expected = abs(px - vx) * math.cos(math.radians((py + vy) / 2)) / abs(py - vy)
    assert abs(ax - bx) / abs(ay - by) == pytest.approx(expected, rel=0.05)


def test_a_zoom_inset_on_a_curved_plane_hides_none_of_the_countries_shown():
    """Six countries of Europe with Paris, Versailles and Saint-Denis (Albers): each corner holds
    a country shown as the plane draws it (the top left, Sweden's coast), the inset under the
    map. Its corners were judged on the atlas's points, not the plane's: the inset in the top
    left corner, over Sweden's."""
    body = (
        '#map(countries: ("France", "Germany", "Poland", "Spain", "Italy", "Sweden"),'
        ' cities: ("Paris", "Versailles", "Saint-Denis", "Berlin"){})'
    )
    svg, flat = compile_svg(body.format("")), compile_svg(body.format(", zoom: false"))
    (inset,) = [
        t for element, t in _placed(svg) if element.get("fill") == "#ffffff" and element.get("stroke") == "#3c3c3c"
    ]
    assert _zooms(svg) == 1 and inset[5] >= _height(flat) and _height(svg) > _height(flat)
