"""notosaurus-atlas: a map's frame: what it is asked, a part of the world, a pole, a country's
far parts in insets, the 180th meridian crossed in one piece (atlas_typst: how a map is drawn
here)."""

import io
import re

import pytest
from atlas_typst import VERSION, Refused, atlas_folder, compile_svg, internals, plugin_config, read_data, to_png
from map_helpers import _atlas_folder, _dashed_length, _height, _labels, _width


def test_a_map_frames_what_it_is_asked_and_names_it():
    """Without a country, a river is the map (the Danube, Germany to the Black Sea); a sea
    beside the countries framed is named in the frame (the Atlantic beside France)."""
    danube = compile_svg('#map(rivers: ("Danube",))')
    france = compile_svg('#map(countries: ("France",))')
    assert danube != france
    with_sea = compile_svg('#map(countries: ("France",), waters: ("océan Atlantique",))')
    assert len(re.findall(r"<use|<path", with_sea)) > len(re.findall(r"<use|<path", france))  # its name's glyphs


@pytest.mark.parametrize("part", ["Europe de l’Est", "Asie du Sud-Est", "Afrique de l'Ouest"])
def test_a_map_framed_on_a_part_of_the_world(part):
    """`frame` takes a part of the world, as its refusal said ("Europe de l'Est" was refused):
    its countries framed, a sprawling one (Russia) on its part near the others; `labels: (countries: true)`
    with no country asked names the countries within the frame where their name fits (a map
    framed alone named none)."""
    framed = compile_svg(f'#map(frame: "{part}", labels: (countries: true))')
    assert len(_labels(framed)) >= 2
    assert _labels(compile_svg(f'#map(frame: "{part}", labels: (countries: false))')) == []
    assert framed != compile_svg(
        f'#map(frame: "{"Afrique" if "Afrique" in part else "Asie" if "Asie" in part else "Europe"}",'
        " labels: (countries: true))"
    )


def test_a_ring_round_the_pole_drawn_without_its_seam():
    """Natural Earth cuts a ring that goes round the world along the 180th meridian and the
    pole (Antarctica's): seen from above the pole, its outline drew a line from its coast to
    the pole. The outline leaves its seams out, the land stays whole."""
    from PIL import Image

    svg = compile_svg('#map(pole: "south", countries: ("Antarctique",), labels: false)')
    image = Image.open(io.BytesIO(to_png(svg))).convert("L")
    (w, h) = image.size
    # (the pole at the middle; the 180th meridian down from it, short of the Ross Sea's coast)
    assert all(image.getpixel((w // 2, h // 2 + dy)) > 200 for dy in range(3, h // 15))


def test_a_water_named_where_it_is_on_a_map_centred_on_a_pole():
    """A water's name goes at its own place, as drawn: on a map centred on the pole, the Arctic
    Ocean's was put where its longitude and latitude would be on a flat map, in a corner."""
    from PIL import Image, ImageChops

    def drawn(labels):
        body = f'#map(pole: "north", waters: ("océan Arctique",), labels: {labels})'
        svg = compile_svg(body)
        return Image.open(io.BytesIO(to_png(svg))).convert("RGB")

    # (where the name is: what it changes on the map)
    (x0, y0, x1, y1) = ImageChops.difference(drawn("true"), drawn("false")).getbbox()
    (w, h) = drawn("false").size
    assert w / 4 < (x0 + x1) / 2 < 3 * w / 4 and h / 4 < (y0 + y1) / 2 < 3 * h / 4


def test_a_region_that_is_a_country_named_and_in_its_inset():
    """A region the atlas has as a country (Greenland among Denmark's regions, the Faroes):
    named like any region asked, and drawn in the inset it has when asked among the countries;
    an ordinary region (Brittany) named as ever, in no inset."""
    asked = '#map(countries: ("Danemark",), regions: ("Groenland",){})'
    assert compile_svg(asked.format(", labels: false")) == compile_svg(
        '#map(countries: ("Danemark", "Groenland"), labels: false)'
    )
    assert len(_labels(compile_svg(asked.format(", insets: false")))) == 1
    assert _labels(compile_svg(asked.format(", insets: false, labels: (regions: false)"))) == []
    assert len(_labels(compile_svg('#map(countries: ("Danemark",), regions: ("îles Féroé",), insets: false)'))) == 1
    ordinary = '#map(countries: ("France",), regions: ("Bretagne",){})'
    assert len(_labels(compile_svg(ordinary.format("")))) == 1
    assert compile_svg(ordinary.format("")) == compile_svg(ordinary.format(", insets: false"))


@pytest.mark.parametrize(
    ("part", "country"),
    [
        ("Guadeloupe", "France"),  # an overseas department: one of France's regions only
        ("Açores", "Portugal"),
        ("îles Canaries", "Espagne"),  # a group of provinces, by CLDR's name
        ("Hawaï", "États-Unis"),
        ("Svalbard", "Norvège"),
        ("Pays-Bas caribéens", "Pays-Bas"),  # Bonaire, Saba and Sint Eustatius: one ISO code
        ("Galápagos", "Équateur"),
    ],
)
def test_a_countrys_far_part_is_a_place_of_its_own(part, country):
    """Any country's far part (an overseas department, an archipelago across the sea) found
    by its name like a country, its map framed on it: "Guadeloupe" was refused as a country,
    then as a relief, and the drawing fell back to SVG."""
    alone = compile_svg(f'#map(countries: ("{part}",), labels: false)')
    assert alone != compile_svg(f'#map(countries: ("{country}",), labels: false)')


def test_a_country_with_its_far_parts_draws_them_in_insets():
    """A country with its far parts or lands (Denmark, Greenland and the Faroes; the United
    States with Hawaii): the country's map, each far one in an inset under it, named; not a
    world map where the country is a speck. `insets: false`: where they lie, one map."""
    for asked in ('"Danemark", "Groenland", "îles Féroé"', '"États-Unis", "Hawaï", "Porto Rico"'):
        insets = compile_svg(f"#map(countries: ({asked}), labels: false)")
        one = compile_svg(f"#map(countries: ({asked}), labels: false, insets: false)")
        assert _height(insets) > _height(one) * 1.2, asked
    # (a land near its country, Jersey by the United Kingdom: no inset)
    near = compile_svg('#map(countries: ("Royaume-Uni", "Jersey"), labels: false)')
    assert near == compile_svg('#map(countries: ("Royaume-Uni", "Jersey"), labels: false, insets: false)')


def test_a_far_part_a_city_is_in_drawn_in_its_inset():
    """France with Cayenne and Fort-de-France: the map stretched across the Atlantic to them,
    France a speck. A city asked in a far part of a country shown: that part in an inset, the
    city in it; a city on the country's own land: no inset."""
    insets = compile_svg('#map(countries: ("France",), cities: ("Paris", "Cayenne", "Fort-de-France"), labels: false)')
    one = compile_svg(
        '#map(countries: ("France",), cities: ("Paris", "Cayenne", "Fort-de-France"), labels: false, insets: false)'
    )
    assert _height(insets) > _height(one) * 1.2
    near = compile_svg('#map(countries: ("France",), cities: ("Paris", "Lyon"), labels: false)')
    assert near == compile_svg('#map(countries: ("France",), cities: ("Paris", "Lyon"), labels: false, insets: false)')


_US = '#map(countries: "United States", cities: ("Washington", "New York", "Los Angeles"{}){})'


def test_a_countrys_far_parts_like_its_main_land_drawn_in_insets_always():
    """The United States alone: the contiguous states, Alaska and Hawaii each in an inset under
    them, named, as a school atlas draws them, their cities asked or not (Alaska and Hawaii were
    not drawn at all). A country's overseas départements (France's) only when asked; a part its
    country's frame nearly reaches (Kaliningrad beside Russia) on its map, in no inset."""
    alone = compile_svg(_US.format("", ""))
    assert alone == compile_svg(_US.format("", "").replace('"United States"', '("United States", "Alaska", "Hawaii")'))
    assert _height(alone) > _height(compile_svg(_US.format("", ", insets: false"))) * 1.2
    russia = '#map(countries: ("Russia", "Kaliningrad"), cities: ("Moscow", "Kaliningrad"), labels: false{})'
    assert compile_svg(russia.format("")) == compile_svg(russia.format(", insets: false"))


def test_an_inset_at_a_sensible_size():
    """An inset is half the map's width at most and half its main map's height: Hawaii's, alone
    under the United States, was as large as the map, taller than the states' map."""
    main = _height(compile_svg(_US.format("", ", insets: false")))
    honolulu = _height(compile_svg('#map(countries: "United States", cities: ("Washington", "Honolulu"))'))
    assert honolulu - main < main * 0.75, (honolulu, main)


@pytest.mark.parametrize(
    "wrong",
    ["0pt", "-2cm", "auto", "50%", "50% + 1cm", "10em", "1fr", "8", '"8cm"'],
)
def test_a_width_or_a_height_not_a_length_on_the_page_said(wrong):
    """width and height are lengths on the page, more than 0pt: 0pt divided by zero, a negative
    one drew the map mirrored, auto, a ratio, a fraction, a number or a length of the font (em)
    stopped on Typst's own errors, saying nothing of the option."""
    for key, way in (("width", "across"), ("height", "down")):
        with pytest.raises(Refused, match=f"{key} is a length on the page, the most the map takes {way}"):
            compile_svg(f'#map(countries: "France", {key}: {wrong})')


def test_a_width_or_a_height_its_grid_or_its_insets_leave_no_room_in_said():
    """The grid's labels around the map take their room within width and height, the insets
    under it theirs (each framed, a gutter between them): a size they leave nothing of drew the
    map mirrored, or its insets so; refused, the room they take said. A small one they leave room
    in, drawn."""
    with pytest.raises(Refused, match=r"its grid's labels around it: [\d.]+pt across, [\d.]+pt down"):
        compile_svg('#map(countries: "Italy", grid: true, width: 30pt)')
    with pytest.raises(Refused, match=r"its grid's labels around it: .* not 226\.77pt × 10pt"):
        compile_svg('#map(countries: "Italy", grid: true, height: 10pt)')
    compile_svg('#map(countries: "Italy", grid: true, width: 60pt, height: 40pt)')
    with pytest.raises(Refused, match=r"its insets under it side by side, .* more than 12pt for 2 insets, not 10pt"):
        compile_svg('#map(countries: "United States", width: 10pt)')
    compile_svg('#map(countries: "United States", width: 13pt)')
    compile_svg('#map(countries: "France", width: 2pt, height: 2pt)')


def test_a_city_of_a_far_state_in_its_inset_the_map_not_stretched():
    """Anchorage asked with the United States: in Alaska's inset, the states' map as without it
    (it was stretched up and west to Alaska, most of it the sea and Canada); Honolulu in
    Hawaii's."""
    without = compile_svg(_US.format("", ""))
    both = compile_svg(_US.format(', "Anchorage", "Honolulu"', ""))
    assert _height(both) == _height(without)
    assert len(_labels(both)) == len(_labels(without)) + 2


def test_a_river_of_a_far_state_in_its_inset_the_others_on_the_map():
    """The United States with the Mississippi and the Yukon: the Yukon in Alaska's inset, the
    Mississippi on the states' map, the map as with the Mississippi alone; the insets were each
    given every river and framed on them, Alaska and Hawaii specks beside the Mississippi."""
    river = '#map(countries: "United States", rivers: ({}))'
    alone, both = compile_svg(river.format('"Mississippi",')), compile_svg(river.format('"Mississippi", "Yukon"'))
    assert _height(both) == _height(alone)
    assert len(_labels(both)) == len(_labels(alone)) + 1 == 2


def test_a_countrys_copies_of_its_far_parts_found():
    """Natural Earth's countries hold some far parts the atlas has as places of their own,
    coarser (France's five overseas départements, Portugal's Azores and Madeira, Hawaii,
    Kaliningrad…): each such copy found (within its part's box), the country's other land kept."""
    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    parts: dict = {}
    for code, c in countries.items():
        if "t" in c and "o" in c:
            parts.setdefault(c["o"], []).append(code)
    left = {}
    for owner, codes in parts.items():
        boxes = [countries[c]["b"] for c in codes]
        typst_boxes = "(" + "".join(f"({x0}, {y0}, {x1}, {y1})," for x0, y0, x1, y1 in boxes) + ")"
        rings = f'cbor("preview/notosaurus-atlas/{VERSION}/atlas.cbor").countries.at("{owner}").r'
        kept = internals(f"#metadata(without-copies({rings}, {typst_boxes}).len()) <found>")
        left[owner] = (len(countries[owner]["r"]) - kept, kept)
    copied = {o for o, (gone, _) in left.items() if gone}
    assert {"FRA", "PRT", "ESP", "USA", "RUS", "NOR", "ECU", "MUS", "SLB"} <= copied, left
    assert left["FRA"][0] == 6 and all(kept > 0 for _, kept in left.values()), left


@pytest.mark.parametrize("part", ["La Réunion", "Mayotte", "Martinique"])
def test_a_far_part_shown_without_its_countrys_outline_under_it(part):
    """La Réunion drawn white on its own outline, and grey under it France's own outline of it
    (another source's), showing at its edges in an inset. Its country's outline of it left
    out: no grey within the island's bounds."""
    from PIL import Image

    png = Image.open(io.BytesIO(to_png(compile_svg(f'#map(countries: ("{part}",), labels: false)')))).convert("RGB")
    w, h = png.size
    inner = png.crop((w // 10, h // 10, w - w // 10, h - h // 10))
    pixels = inner.load()
    white = [(x, y) for x in range(inner.width) for y in range(inner.height) if pixels[x, y] == (255, 255, 255)]
    x0, x1 = min(x for x, _ in white), max(x for x, _ in white)
    y0, y1 = min(y for _, y in white), max(y for _, y in white)
    grey = sum(1 for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if all(abs(c - 228) <= 3 for c in pixels[x, y]))
    assert grey == 0, (part, grey)


def test_circles_zones_and_a_frame_on_a_country_with_far_parts():
    """A country with its far parts (France and Guadeloupe) and circles, a zone or a frame:
    one map with them (the map with insets took none of them: "unexpected argument")."""
    for extra in (
        'cities: ("Paris",), circles: (values: ("Paris": 2), unit: "millions")',
        'zones: ((legend: "Z", regions: ("Bretagne",)),)',
        'frame: "France"',
    ):
        svg = compile_svg(f'#map(countries: ("France", "Guadeloupe"), {extra})')
        assert svg.startswith("<svg"), extra


def test_a_copy_round_the_world_left_out_when_it_misses_the_frame():
    """On a map crossed by routes each ring may be drawn moved by ±360°: only the copies that
    meet the frame are worked out (a world map's rings once, not three times): the geometry
    plugin's, each copy drawn its move."""
    full = 36000
    (middle, east_edge, east_frame) = internals(
        "#let drawn(b, frame) = plugin-rings(((p: ((b.at(0), b.at(1)), (b.at(2), b.at(1)), (b.at(2), b.at(3)),"
        " (b.at(0), b.at(3))), b: b),), config: cbor.encode("
        + plugin_config(
            fx0="frame.at(0)", fy0="frame.at(1)", fx1="frame.at(2)", fy1="frame.at(3)", spans=f"(0, {full}, -{full})"
        )
        + ")).first().first().first().map(copy => copy.first())\n"
        "#metadata((\n"
        "  drawn((-1000, 0, 1000, 500), (-18900, -9000, 18900, 9000)),\n"
        "  drawn((17000, 0, 18000, 500), (-18900, -9000, 18900, 9000)),\n"
        "  drawn((17000, 0, 18000, 500), (10000, -9000, 20000, 9000)),\n"
        ")) <found>"
    )
    assert middle == [0], middle
    assert sorted(east_edge) == [-full, 0], east_edge  # its copy moved west meets the frame's west edge
    assert east_frame == [0], east_frame


def test_a_frame_on_a_region_of_the_maps_countries_before_a_country_elsewhere():
    """A map of the United States framed on "Georgia" was framed on the country of the
    Caucasus (the world, from Atlanta to Tbilisi): a region of the map's own countries comes
    first, as its code would say."""
    body = (
        '#map(countries: ("United States",), regions: ("Georgia", "Florida"), frame: ("{}", "Florida"), labels: false)'
    )
    assert compile_svg(body.format("Georgia")) == compile_svg(body.format("US-GA"))
    assert compile_svg('#map(countries: ("Armenia",), frame: "Georgia", labels: false)').startswith("<svg")


def test_coordinates_across_the_180th_meridian_framed_the_short_way():
    """A line, a zone's outline or points on either side of the 180th meridian (Fiji's): the
    Pacific around them, the line and the outline across it in one piece; they were framed
    from 179° west to 179° east, the whole world, the line drawn across it."""
    line = compile_svg('#map(lines: ((name: "L", through: ((-17, 178), (-17, -178))),))')
    zone = compile_svg(
        '#map(countries: ("Fiji",), zones: ((legend: "Z", around: ((-15, 175), (-15, -175), (-20, -175),'
        " (-20, 175))),))"
    )
    points = compile_svg('#map(points: ((name: "A", at: (-17, 179)), (name: "B", at: (-17, -179))))')
    for svg in (line, zone, points):
        assert svg.count('fill="#e4e4e4"') < 20  # (the world's countries in grey: not drawn)
    a, b = (float(x) for x in re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\(([\d.]+) ', points))
    assert abs(a - b) < 0.6 * _width(points)
    assert _dashed_length(zone) < 4 * _width(zone)  # (its outline once round, never across the page)


def test_every_shape_across_the_180th_meridian_in_one_piece():
    """Every sea, relief and region Natural Earth cuts along the 180th meridian (the Bering
    Sea, the Aleutians, Chukotka) is one shape on one side of it: no two of its rings meet
    along the meridian (a side of one on it beside a side of another), unless it goes round the
    whole world (the Arctic Ocean). Its halves were simplified apart, as coarsely as if each
    were as wide as the world, drawn as a wedge with a seam between them."""
    folder = atlas_folder()
    found = [*read_data(folder / "waters.cbor"), *read_data(folder / "reliefs.cbor")]
    for path in sorted((folder / "regions").glob("*.cbor")):
        regions = read_data(path)
        found += [*regions["units"], *regions["groups"]]

    def on_meridian(ring: list) -> list:  # (its sides along the meridian: their latitudes)
        sides = zip(ring, ring[1:] + ring[:1], strict=True)
        return [sorted((a[1], b[1])) for a, b in sides if abs(a[0]) == abs(b[0]) == 180 * 100 and a[1] != b[1]]

    def met(place: dict) -> bool:
        seams = [on_meridian(r) for r in place["r"]]
        return any(
            s[0] < t[1] and t[0] < s[1] for i, a in enumerate(seams) for b in seams[i + 1 :] for s in a for t in b
        )

    cut = [
        place["n"][0] for place in found if place.get("r") and place["b"][2] - place["b"][0] < 360 * 100 and met(place)
    ]
    assert not cut, cut


def test_a_sea_across_the_180th_meridian_drawn_in_one_piece():
    """The Bering Sea, its larger half east of the 180th meridian: drawn as one shape, as finely
    as a sea of its size anywhere (before: a wedge across the map, its west half nine points,
    light triangles along the meridian), its name inside it."""
    import shapely

    svg = compile_svg('#map(waters: ("Bering Sea",), width: 12cm, height: 8cm)')
    (sea,) = re.findall(r'<path fill="#b5d2ec"[^>]*\sd="([^"]*)"', svg)
    assert sea.count("l ") + sea.count("v ") + sea.count("h ") >= 50
    (bering,) = [w for w in read_data(atlas_folder() / "waters.cbor") if "Bering Sea" in w["n"]]
    sea_shape = shapely.Polygon([(x / 100, y / 100) for x, y in bering["r"][0]])
    assert len(bering["r"]) == 1 and sea_shape.is_valid
    assert sea_shape.contains(shapely.Point(bering["at"][0][0] / 100, bering["at"][0][1] / 100))


def test_an_outline_across_the_180th_meridian_drawn_without_its_seam():
    """Russia, cut along the 180th meridian (Chukotka, Wrangel Island): its outline drawn
    without the seam, a line down the land along the meridian before. Seen from the pole,
    Chukotka's east (moved by 360° to Russia's side, at 190°) lost its coast's outline: a side
    beyond the meridian was taken for a seam."""
    from PIL import Image

    image = Image.open(
        io.BytesIO(
            to_png(compile_svg('#map(countries: ("Russia",), cities: ("Anadyr",), frame: "Chukotka", labels: false)'))
        )
    ).convert("L")
    (w, h) = image.size
    pixels = image.load()
    assert pixels is not None
    longest = 0  # (the longest run of dark pixels down a column)
    for x in range(w):
        run = 0
        for y in range(h):
            run = run + 1 if pixels[x, y] < 100 else 0  # type: ignore[operator]
            longest = max(longest, run)
    assert longest < h / 6, (longest, h)
    # A side on the meridian beside the other half's (either edge of the world) is a seam; one
    # with no land beyond it (Taveuni's coast, its east half too small for the atlas) is not,
    # nor one beyond the meridian
    half = "((18000, 6500), (18000, 6600), (17900, 6600))"
    other = "((-18000, 6600), (-18000, 6500), (-17900, 6500))"
    beyond = "((19000, 6500), (19000, 6600), (19100, 6600))"
    # (the geometry plugin's seams: each ring with the others of its shape, `g`, on a page as
    # large as the world, its points as they are)
    config = plugin_config()
    found = internals(
        f"#let (half, other, beyond) = ({half}, {other}, {beyond})\n"
        "#let seams(ring, rings) = plugin-rings(rings.map(r => (p: r, g: 0, l: 0)), config: cbor.encode("
        + config
        + "))"
        ".at(rings.position(r => r == ring)).first().at(1).len()\n"
        "#metadata((seams(half, (half, other)), seams(other, (half, other)), seams(half, (half,)),"
        " seams(beyond, (beyond, half)))) <found>"
    )
    assert found == [1, 1, 0, 0]


def _extent(*boxes: tuple[float, float, float, float], least: float = 4) -> tuple[float, float]:
    """The frame's width and height, in degrees, around boxes (x0, y0, x1, y1, in degrees)."""
    found = internals(
        "#let s = atlas-scale\n"
        "#let m = (boxes: ("
        + "".join("(" + ", ".join(f"{v} * s" for v in box) + ")," for box in boxes)
        + "), framed: true, seas: (), lands: (), lines: (), moving: false, s: s)\n"
        f"#let e = frame-extent(m, {least})\n"
        "#metadata((e.w / s, e.h / s)) <found>"
    )
    return found[0], found[1]


def test_a_frame_grows_points_to_their_region_and_frames_areas_close():
    """Points alone (a city, sites, a line's) are framed 4° around at least, their region and
    names shown; areas are grown the less the more they span, their own extent once their longer
    side reaches 4°: a region's areas 3° by 1.5° fill their map, never a band in a square of 4.8°."""
    assert _extent((10, 0, 10, 0)) == pytest.approx((4.8, 4.8))
    assert _extent((0, 0, 0, 0), (2, 1, 2, 1)) == pytest.approx((4.8, 4.8))
    w, h = _extent((0, 0, 3, 1.5))
    assert w == pytest.approx(3 * 1.2, rel=1e-3) and h == pytest.approx(3 * 1.2 * 0.55, rel=1e-3)
    # (between: grown by what they lack of 4°)
    assert _extent((0, 0, 1, 1)) == pytest.approx((3.6, 3.6), rel=1e-3)
    # (a long one as ever: neither a strip nor a band)
    w, h = _extent((0, 0, 10, 2))
    assert w == pytest.approx(12, rel=1e-3) and h == pytest.approx(12 * 0.55, rel=1e-3)


def test_a_regional_map_draws_the_fine_outlines():
    """A map whose scale shows more than the atlas's outlines keep (a region, an island: Corsica
    on a map of 6 cm) draws each country's fine outline (fine/<code>.cbor): Corsica's coast on
    more points than its whole ring has in atlas.cbor, the Gulf of Porto and the calanques seen;
    it drew that ring, angular (#133)."""
    svg = compile_svg('#map(countries: "France", frame: "Corse", labels: false, width: 6cm, height: 8cm)')
    drawn = max(len(re.findall(r"[lL] ", d)) for d in re.findall(r'<path fill="#ffffff"[^>]*\sd="([^"]+)"', svg))
    atlas = read_data(atlas_folder() / "atlas.cbor")
    (corsica,) = [r for r in atlas["countries"]["FRA"]["r"] if all(850 <= x <= 960 and 4100 <= y <= 4320 for x, y in r)]
    assert drawn > 1.5 * len(corsica), (drawn, len(corsica))


def test_each_fine_file_holds_its_country_s_regions_in_their_places():
    """fine/<code>.cbor, a country's outlines for a regional map: its regions' units and groups in
    regions/<code>.cbor's order (a region found by its place there drawn by the same place here),
    each with rings; its own outline, when it has one, on more points than atlas.cbor's."""
    folder = atlas_folder()
    atlas = read_data(folder / "atlas.cbor")
    assert len(atlas["fine"]) > 200
    for code in atlas["fine"]:
        fine = read_data(folder / "fine" / f"{code}.cbor")
        if "u" in fine:
            regions = read_data(folder / "regions" / f"{code}.cbor")
            assert (len(fine["u"]), len(fine["g"])) == (len(regions["units"]), len(regions["groups"])), code
            assert all(u["r"] for u in fine["u"] + fine["g"]), code
        if "r" in fine:
            assert sum(map(len, fine["r"])) > sum(map(len, atlas["countries"][code]["r"])), code


@pytest.mark.parametrize(
    ("small", "neighbours"), [("LUX", ("BEL", "FRA", "DEU")), ("AND", ("FRA", "ESP")), ("LIE", ("CHE", "AUT"))]
)
def test_a_small_country_s_fine_border_is_its_neighbours(small, neighbours):
    """On a regional map, a small country among others (smaller than SMALL_LAND across) is drawn
    on its fine outline as they are: its border one line with theirs. It kept its own, beside
    their fine one, a few km² of each in the other (Luxembourg and Belgium, 35 km²)."""
    import shapely

    folder = atlas_folder()
    atlas = read_data(folder / "atlas.cbor")

    def drawn(code: str):
        fine = read_data(folder / "fine" / f"{code}.cbor") if code in atlas["fine"] else {}
        rings = fine.get("r") or atlas["countries"][code]["r"]
        return shapely.union_all([shapely.Polygon(r).buffer(0) for r in rings if len(r) >= 3])

    for n in neighbours:
        # (in the atlas's units squared, a hundredth of a degree's: some 0.8 km² each)
        assert drawn(small).intersection(drawn(n)).area < 2, n


def test_a_regional_map_draws_its_rivers_on_their_fine_lines():
    """A regional map draws a river on its fine lines (fine/rivers.cbor), as it draws the coasts:
    the Loire on a map of the Pays de la Loire on more segments than its rivers.cbor line has
    points there (half a degree around the region), its meanders seen; it drew that line."""
    svg = compile_svg(
        '#map(countries: "France", frame: "Pays de la Loire", rivers: ("Loire",), labels: false, width: 9cm)'
    )
    drawn = sum(len(re.findall(r"[lL] ", d)) for d in re.findall(r'<path[^>]*stroke="#3b7dc4"[^>]*\sd="([^"]+)"', svg))
    folder = atlas_folder()
    (region,) = [g for g in read_data(folder / "regions" / "FRA.cbor")["groups"] if "pays de la loire" in g["k"]]
    x0, y0, x1, y1 = region["b"]
    (loire,) = [r for r in read_data(folder / "rivers.cbor") if "loire" in r["k"]]
    there = [p for line in loire["l"] for p in line if x0 - 50 <= p[0] <= x1 + 50 and y0 - 50 <= p[1] <= y1 + 50]
    assert drawn > 1.5 * len(there), (drawn, len(there))


def test_each_kind_s_fine_file_holds_its_places_in_their_order():
    """fine/rivers.cbor, fine/reliefs.cbor, fine/waters.cbor and fine/lakes.cbor: one entry for each
    place of rivers.cbor, reliefs.cbor, waters.cbor and atlas.cbor's lakes, in their order (a place
    found by its place there drawn by the same place here), its lines or rings finer, or none."""
    folder = atlas_folder()
    for kind, places in (
        ("rivers", read_data(folder / "rivers.cbor")),
        ("reliefs", read_data(folder / "reliefs.cbor")),
        ("waters", read_data(folder / "waters.cbor")),
        ("lakes", read_data(folder / "atlas.cbor")["lakes"]),
    ):
        fine = read_data(folder / "fine" / f"{kind}.cbor")
        assert len(fine) == len(places), kind
        key = "l" if kind == "rivers" else "r"
        finer = [(f, p) for f, p in zip(fine, places, strict=True) if f]
        assert len(finer) > len(places) / 10, kind
        assert all(sum(map(len, f[key])) > sum(map(len, p[key])) for f, p in finer), kind


@pytest.mark.parametrize("code", ["RUS", "CAN", "USA"])
def test_a_large_country_s_fine_regions_as_fine_as_its_neighbours(code):
    """A large country's fine regions at FINE_TOLERANCE, as its neighbours' fine outlines: their
    outline on more points than the country's own in atlas.cbor. At its extent over FINE_DETAIL
    (Russia's 0.15°) it was coarser than that outline, beside Poland's and Lithuania's fine one
    around Kaliningrad, Maine's along New Brunswick."""
    folder = atlas_folder()
    fine = read_data(folder / "fine" / f"{code}.cbor")
    own = read_data(folder / "atlas.cbor")["countries"][code]["r"]
    assert sum(map(len, fine["o"]["r"])) > sum(map(len, own)), code


def test_a_far_part_s_fine_outline_its_country_s():
    """A far part (Svalbard, Alaska, Kaliningrad, French Guiana) has a fine outline, its country's
    fine one where it lies, on more points than its own in atlas.cbor: never fine, Svalbard drew
    angular on a map of its own, as in an inset."""
    folder = atlas_folder()
    atlas = read_data(folder / "atlas.cbor")
    for name in ("svalbard", "alaska", "kaliningrad", "guyane"):
        (code,) = [c for c, v in atlas["countries"].items() if "t" in v and name in v["k"]]
        assert code in atlas["fine"], name
        fine = read_data(folder / "fine" / f"{code}.cbor")
        assert sum(map(len, fine["r"])) > sum(map(len, atlas["countries"][code]["r"])), name


def test_a_water_a_country_s_fine_regions_surround_stays_water():
    """The waters a country's fine regions close (Lac Saint-Pierre, the St. Lawrence's banks met
    on the grid at Quebec; the Limfjord; Lake Pontchartrain) are kept with their outline ("h") and
    drawn as water over it, on a map of Central Jutland: the outline, their union's outer rings
    alone, drew them white, as land (and so does its own fine outline's, without its regions).
    Another country's land in them is none: Lesotho, in South Africa's regions, never a lake."""
    import shapely

    folder = atlas_folder()

    def in_a_hole(code: str, x: float, y: float) -> bool:
        fine = read_data(folder / "fine" / f"{code}.cbor")
        return any(shapely.Polygon(r).contains(shapely.Point(x, y)) for r in fine.get("h", {}).get("r", []))

    assert in_a_hole("CAN", -7249, 4637) and in_a_hole("DNK", 825, 5597) and in_a_hole("USA", -9008, 3021)
    assert not in_a_hole("ZAF", 2816, -2961)
    regioned = compile_svg('#map(countries: "Denmark", regions: ("Jutland-Central",), labels: false)')
    plain = compile_svg('#map(countries: "Denmark", labels: false)')
    # (its own fine outline's, without its regions, the same: drawn as water too)
    assert regioned.count('fill="#e8f1f8"') == plain.count('fill="#e8f1f8"')


def test_a_water_a_country_s_fine_outline_closes_stays_water():
    """The waters a country's own fine outline closes ("w"), its regions not drawn: the Garonne
    below Bordeaux, the sea's at 1:10m up to the city, its banks met on the grid at the Bec
    d'Ambès, left a hole the outline, its outer rings alone, drew white, as land; the river ended
    some 11 km short of the coast drawn. Kept and drawn as water on a map of the Gironde. Another
    country's land in one is none: San Marino, in Italy's, never a lake."""
    import shapely

    folder = atlas_folder()

    def in_a_water(code: str, x: float, y: float) -> bool:
        fine = read_data(folder / "fine" / f"{code}.cbor")
        return any(shapely.Polygon(r).contains(shapely.Point(x, y)) for r in fine.get("w", {}).get("r", []))

    assert in_a_water("FRA", -55, 4497)
    assert not in_a_water("ITA", 1245, 4394)
    svg = compile_svg('#map(countries: "France", frame: "Gironde", labels: false)')
    regioned = compile_svg('#map(countries: "France", regions: ("Gironde",), frame: "Gironde", labels: false)')
    assert svg.count('fill="#e8f1f8"') == regioned.count('fill="#e8f1f8"') > 0


def test_a_country_s_whole_on_a_large_page_on_its_own_outline():
    """A country's whole on a large page (France on 17 cm: a frame some 12° across) on its own
    outline, as on a small one: the fine level is a region's, an island's (FINE-SPAN). It drew
    France fine there, its SVG twice as large: more segments than its atlas.cbor outline has
    points."""
    svg = compile_svg('#map(countries: "France", labels: false, width: 17cm, height: 15cm)')
    drawn = sum(len(re.findall(r"[lL] ", d)) for d in re.findall(r'<path fill="#ffffff"[^>]*\sd="([^"]+)"', svg))
    france = read_data(atlas_folder() / "atlas.cbor")["countries"]["FRA"]["r"]
    assert drawn <= sum(map(len, france)), drawn


def _shapes(svg: str) -> list[tuple[str, str]]:
    """The lands' shapes as drawn: each grey land's and each shown country's outline path, its own
    move (a `transform` of its own, none when it lies where its points say) and its points."""
    found = []
    for tag in re.findall(r"<path [^>]*>", svg):
        if 'fill="#e4e4e4"' in tag or ('stroke="#000000"' in tag and 'stroke-width="0.7"' in tag):
            move = re.search(r'\stransform="([^"]+)"', tag)
            found.append((move.group(1) if move else "", re.search(r'\sd="([^"]+)"', tag).group(1)))
    return sorted(found)


@pytest.mark.parametrize(
    "around",
    [
        "#grid(columns: 2, align: horizon, column-gutter: 14pt, {map}, [x])",
        "#set text(dir: rtl)\n#{map}",
        "#align(center + bottom, block(height: 9cm, {map}))",
    ],
)
def test_a_map_s_shapes_where_their_points_say_whatever_the_document_s_alignment(around):
    """A map's shapes are placed at its top left, their points alone moving them, never by the
    document's alignment or direction: in a grid's cell `align: horizon` (the manual's cover,
    France beside Europe), each shape crossing the frame's bottom edge (Spain, Sardinia) was
    raised by half its overflow, Spain's border above France's along the Pyrenees, Sardinia on
    Corsica's tip; in a text right to left, every shape pushed against the right edge."""
    body = 'map(countries: "France", cities: ("Paris",), labels: false, width: 7cm, height: 7cm)'
    alone = _shapes(compile_svg("#" + body))
    assert any(d.count("M") for _, d in alone) and all(move == "" for move, _ in alone)
    assert _shapes(compile_svg(around.replace("{map}", body))) == alone
