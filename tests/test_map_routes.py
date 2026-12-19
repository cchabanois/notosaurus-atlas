"""notosaurus-atlas: routes and flows: a sea route by sea, a land route from place to place,
their places and passages, their colours, arrows and legend, their frame (atlas_typst: how a map
is drawn here)."""

import itertools
import re

import pytest
from atlas_typst import ROOT, Refused, atlas_folder, compile_svg, land, read_data
from map_helpers import _apart, _atlas_folder, _colours, _fills, _labels, _query, _rings, _ways


def _land():
    """The atlas's land as a sea route sees it: its countries, islands too small to be in the
    way left out (tools/atlas.py, SEA_ISLAND), a turn east and west too."""
    import sys

    import shapely
    import shapely.affinity

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas_seaways

    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    world = land([r for c in countries.values() for r in c["r"]])
    # (a land's holes water: its lakes, a sea a closed passage leads into, the Black Sea)
    parts = [g for g in getattr(world, "geoms", [world]) if g.area >= atlas_seaways.SEA_ISLAND]
    whole = shapely.union_all(parts)
    return shapely.union_all([shapely.affinity.translate(whole, dx) for dx in (-360, 0, 360)])


@pytest.mark.parametrize(
    ("route", "check"),
    [
        # Round Africa when no canal is named (Vasco da Gama's), through Suez when it is
        ('(legend: "A", places: ("Lisbonne", "Calicut"))', lambda way: min(y for _, y in way) < -34),
        ('(legend: "A", places: ("Lisbonne", "canal de Suez", "Calicut"))', lambda way: min(y for _, y in way) > 0),
        # A port at a canal's mouth opens it, leaving or coming
        ('(legend: "A", places: ("Singapour", "Suez", "Rotterdam"))', lambda way: min(y for _, y in way) > 0),
        ('(legend: "A", places: ("Rotterdam", "Suez"))', lambda way: min(y for _, y in way) > 25),
        # Through the straits (Gibraltar, the Dardanelles and the Bosporus; the Danish ones)
        ('(legend: "A", places: ("Marseille", "Odessa"))', lambda way: True),
        ('(legend: "A", places: ("Rotterdam", "Saint-Pétersbourg"))', lambda way: True),
        # Through a passage the atlas has as a point (Hormuz: Wikidata's), by it
        (
            '(legend: "A", places: ("Basra", "détroit d\'Ormuz", "Bombay"))',
            lambda way: any(abs(x - 56.5) + abs(y - 26.6) < 1.5 for x, y in way),
        ),
        # Across the Pacific, not round the world; never through the Arctic's ice
        (
            '(legend: "A", places: ("Shanghai", "Los Angeles"))',
            lambda way: max(x for x, _ in way) - min(x for x, _ in way) < 180,
        ),
        ('(legend: "A", places: ("Rotterdam", "Shanghai"))', lambda way: max(y for _, y in way) < 66.5),
    ],
)
def test_a_sea_route_goes_by_sea(route, check):
    """A sea route's way is computed over the sea: none of its legs crosses land, but a port's
    way in from its coast (a city a little inland, up its river's mouth: to its port, and from
    there to the nodes it sees) and a passage the land closes, joined (the Bosporus at 1:10m:
    ways.cbor's "joined")."""
    import shapely

    land = _land()
    (way,) = _ways(route)
    folder, _ = _atlas_folder()
    cities = {(c["x"] / 100, c["y"] / 100) for c in read_data(folder / "atlas.cbor")["cities"]}
    ways = read_data(folder / "ways.cbor")
    cities |= {(p[0] / 100, p[1] / 100) for p in ways["cities"] if p}
    joined = {
        frozenset((ways["p"][i][0] / 100, ways["p"][i][1] / 100) for i in pair) for pair in ways.get("joined", [])
    }
    # (a port's way in, a canal's from end to end: over land)
    seen = lambda p: (round((p[0] + 180) % 360 - 180, 2), p[1])  # noqa: E731  (across the 180th meridian)
    legs = [
        shapely.LineString((a, b))
        for a, b in itertools.pairwise(way)
        if seen(a) not in cities and seen(b) not in cities and frozenset((seen(a), seen(b))) not in joined
    ]
    assert len(legs) > 3
    # (a leg touching a coast at a point, shorter over it than the atlas's grid: not over land)
    assert not any(leg.within(land) or leg.intersection(land).length > 0.01 for leg in legs)
    assert check(way)


def test_an_island_in_the_open_sea_is_a_sea_routes_place():
    """Guam, Réunion, Madeira, the Azores: their nodes were those within a degree of them, and
    the open sea's are further: refused, "not by the sea". Every land no other touches (an
    island) has the nodes seen from off its coast; Magellan's route passes Guam."""
    import shapely

    folder, _ = _atlas_folder()
    countries = read_data(folder / "atlas.cbor")["countries"]
    ways = read_data(folder / "ways.cbor")["countries"]
    areas = {code: land(c["r"]) for code, c in countries.items()}
    # (an island: each piece of land it is on no larger than itself; Baikonur, within Kazakhstan's,
    # none)
    pieces = list(shapely.union_all(list(areas.values())).geoms)
    tree = shapely.STRtree(pieces)
    islands = [
        code
        for code, area in areas.items()
        if all(pieces[j].within(area.buffer(0.05)) for j in tree.query(area, predicate="intersects"))
    ]
    assert {"GUM", "REU", "PMD", "PAZ", "MUS", "CPV", "MDV"} <= set(islands)
    assert [code for code in islands if not ways[code]["s"]] == []
    (way,) = _ways('(legend: "Magellan", places: ("Séville", "Rio de Janeiro", "Guam", "Cebu"))')
    assert min(abs((x - 144.8 + 180) % 360 - 180) + abs(y - 13.4) for x, y in way) < 3  # (unwrapped)


def test_a_country_is_by_the_sea_when_its_own_land_has_a_coast():
    """A country is a sea route's place when its own outline reaches the sea, however short its
    coast (Monaco's, Bosnia's at Neum, Jordan's at Aqaba); one with no coast is not, however near
    the sea (Austria, within a degree of the Gulf of Trieste, was by the sea). A country whose
    only shore is the Caspian's is not either: the Caspian is a lake to the sea ways."""
    ways = read_data(atlas_folder() / "ways.cbor")["countries"]
    coasts = ("SVN", "BEL", "BIH", "IRQ", "COD", "JOR", "MCO", "HRV", "ITA", "RUS", "IRN")
    landlocked = (
        *("AUT", "CHE", "HUN", "SVK", "CZE", "SRB", "MKD", "LUX", "LIE", "BLR", "MDA"),
        *("MLI", "BOL", "PRY", "MNG", "LAO", "AFG", "ETH", "SMR", "VAT"),
        *("KAZ", "TKM", "AZE"),  # (the Caspian's shores alone)
    )
    assert [code for code in coasts if not ways[code]["s"]] == []
    assert [code for code in landlocked if ways[code]["s"] or "p" in ways[code]] == []


@pytest.mark.parametrize("country", ["Austria", "Switzerland", "Kazakhstan"])
def test_a_country_with_no_coast_is_no_sea_routes_place(country):
    """A sea route from a country with no coast refused, said, never drawn from the sea nearest
    it (Austria's from the Gulf of Trieste)."""
    route = f'#map(routes: ((legend: "A", places: ("{country}", "Egypt"), by: "sea"),))'
    with pytest.raises(Refused, match=f".{country}. is not by the sea"):
        compile_svg(route)


@pytest.mark.parametrize("country", ["Slovenia", "Monaco", "Bosnia and Herzegovina", "Jordan"])
def test_a_country_with_a_short_coast_is_a_sea_routes_place(country):
    """A country whose coast is a few kilometres long (Slovenia's, Monaco's, Bosnia's at Neum,
    Jordan's at Aqaba) is by the sea: a sea route goes from it."""
    route = f'#map(routes: ((legend: "A", places: ("{country}", "Egypt"), by: "sea"),))'
    assert compile_svg(route).startswith("<svg")


def test_a_land_route_goes_from_place_to_place():
    """A route by land: straight from each place to the next, in their order."""
    (way,) = _ways('(legend: "Soie", places: ("Xian", "Samarcande", "Bagdad"), by: "land")')
    assert len(way) == 3 and way[0][0] > way[1][0] > way[2][0]


def test_routes_and_flows_drawn_in_their_colours_with_a_legend():
    """Each route and each kind of flow in its own colour, its arrows, and a legend under the
    map: with groups too, theirs beside."""
    plain = compile_svg('#map(cities: ("Lisbonne", "Calicut"), labels: false)')
    route = '(legend: "Vasco de Gama", places: ("Lisbonne", "Calicut"))'
    drawn = compile_svg(f"#map(routes: ({route},), labels: false)")
    assert len(_colours(drawn) - _colours(plain) - {"#000000"}) == 1  # its line and arrows (the legend's text black)
    height = lambda svg: float(re.search(r'height="([\d.]+)pt"', svg).group(1))  # noqa: E731
    flows = (
        '(from: "Mexique", to: "États-Unis", legend: "migrations"), (from: "Maroc", to: "France", legend: "tourisme")'
    )
    both = compile_svg(
        f'#map(routes: ({route},), flows: ({flows}), groups: ((legend: "G", countries: ("Inde",)),), labels: false)',
    )
    assert len(_colours(both) - _colours(drawn)) >= 3  # the two kinds of flows, the group's tint
    assert height(both) > height(plain)


def test_a_legend_written_as_content_drawn_as_its_text():
    """A route's or a flow's legend written as content ([Phosphates]) draws as its text does; a
    flow's crashed ("expected … string, found content")."""
    for body in (
        '#map(flows: ((from: "Maroc", to: "France", legend: {}),))',
        '#map(routes: ((legend: {}, places: ("Lisbonne", "Calicut")),))',
    ):
        assert compile_svg(body.format("[Phosphates]")) == compile_svg(body.format('"Phosphates"'))


def test_routes_and_flows_framed():
    """The frame holds every route's way and every flow's ends: the map of a voyage round
    Africa shows its south, a flow from Mexico to France both."""
    lone = compile_svg('#map(cities: ("Lisbonne", "Calicut"), labels: false)')
    round_africa = compile_svg('#map(routes: ((legend: "A", places: ("Lisbonne", "Calicut")),), labels: false)')

    def aspect(svg: str) -> float:
        size = re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', svg)
        return float(size.group(2)) / float(size.group(1))

    assert aspect(round_africa) > aspect(lone) * 1.3  # down to the Cape: taller
    flow = compile_svg('#map(flows: ((from: "Mexico", to: "Paris"),), labels: false)')
    dots = re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\(([\d.]+) ', flow)
    width = float(re.search(r'width="([\d.]+)pt"', flow).group(1))
    assert len(dots) == 2 and abs(float(dots[0]) - float(dots[1])) > width / 3


@pytest.mark.parametrize(
    ("asked", "said"),
    [
        ('routes: ((legend: "A", places: ("Lisbonne", "Atlantide")),)', r"no place called .Atlantide."),
        ('routes: ((legend: "A", places: ("Lisbonne",)),)', r"fewer than two places"),
        ('routes: ((legend: "A", places: ("Paris", "Calicut")),)', r".Paris. is not by the sea"),
        ('routes: ((legend: "A", places: ("Lisbonne", "mer Caspienne")),)', r"no way by sea"),
        ('routes: ((legend: "A", places: ("Lisbonne", "Calicut"), by: "air"),)', r"by .sea. or by .land."),
        ('routes: ((legend: "A", places: ("Lisbonne", "Calicut"), fill: red),)', r"not .fill."),
        ('routes: (("Lisbonne", "Calicut"),)', r"a route is \(legend"),
        ('flows: ((from: "Maroc"),)', r"a flow is \(from"),
        # (anything but a list where one is asked, or a name alone: refused with its form)
        ("routes: 3", r"a route is \(legend.*; or a list of them, not 3"),
        ('routes: ((legend: "A", places: 3),)', r"a route is \(legend.*; places not 3"),
        ("flows: 3", r"a flow is \(from.*; or a list of them, not 3"),
        ('flows: ((from: 3, to: "France"),)', r"a flow's end is a place, several, .*; not 3"),
        ('flows: ((from: (places: 3, name: "Maghreb"), to: "France"),)', r"a flow's end is a place, .*; places not 3"),
        ('flows: ((from: "Maroc", to: "France", value: "beaucoup"),)', r"value is a number"),
        ('flows: ((from: ("Maroc", "Algérie"), to: "France"),)', r"several places .*from: \(places: \(…\), name: "),
        ("routes: (" + '(legend: "A", places: ("Lisbonne", "Calicut")),' * 11 + ")", r"at most 10 routes"),
    ],
)
def test_a_route_or_flow_wrongly_written_said(asked, said):
    """A route or flow the map can't draw stops the figure, saying why, for the AI to write
    it again; never guessed."""
    with pytest.raises(Refused, match=said):
        compile_svg(f"#map({asked})")


def test_a_city_whose_name_others_share_is_the_one_on_the_way():
    """A route's city whose name other cities bear is the one nearest the places before and
    after it, the most populated only when nothing says otherwise."""
    (east,) = _ways('(legend: "A", places: ("Beyrouth", "Tripoli"), by: "land")')
    (west,) = _ways('(legend: "A", places: ("Tunis", "Tripoli"), by: "land")')
    assert east[-1][0] > 30 > west[-1][0]
    # By sea, among those by the sea: San Francisco after the Panama Canal is the port, not
    # Argentina's town nearer the canal
    (sea,) = _ways('(legend: "A", places: ("Panama Canal", "San Francisco"), by: "sea")')
    assert sea[-1][0] < -100


def test_a_flow_from_a_region_named_tinted_and_from_its_nearest_place():
    """A flow from several places (a region the atlas lacks) is named, its places tinted, its
    arrow leaving from the place nearest where it goes."""
    flow = '(from: (places: ("Mexique", "Brésil", "Colombie"), name: "Amérique latine"), to: "États-Unis")'
    ((start, end),) = _query("read-flows", (flow,), "(r.from.at, r.to.at)")
    folder, _ = _atlas_folder()
    ways = read_data(folder / "ways.cbor")
    assert start == ways["countries"]["MEX"]["at"] and end == ways["countries"]["USA"]["at"]
    # A region's name that is a city's too (Kuwait) is the country
    gulf = '(from: "Inde", to: (places: ("Arabie saoudite", "Koweït"), name: "Golfe"))'
    (kinds,) = _query("read-flows", (gulf,), "r.to.places.map(p => p.kind)")
    assert kinds == ["country", "country"]
    lone = compile_svg('#map(flows: ((from: "Mexique", to: "États-Unis"),), labels: false)')
    region = compile_svg(f"#map(flows: ({flow},), labels: false)")
    assert len(_fills(region)) > len(_fills(lone))  # the region's places


def _arrows(svg: str) -> list[tuple[float, float]]:
    """The flows' arrows: each its width and its line's length (start to end)."""
    found = re.findall(
        r'stroke-width="([\d.]+)" stroke-linecap="butt"[^>]*d="M 0 0m [-\d.]+ [-\d.]+c [-\d. ]*? ([-\d.]+) ([-\d.]+)"',
        svg,
    )
    return [(float(w), (float(dx) ** 2 + float(dy) ** 2) ** 0.5) for w, dx, dy in found]


def test_flows_long_enough_to_see_and_their_widths_apart():
    """On a world map an arrow between neighbours is still long enough to see, and the
    arrows' widths tell their values apart: the least the thinnest, the largest the widest."""
    svg = compile_svg(
        "#map(flows: ("
        '(from: "Allemagne", to: "Espagne", value: 2), (from: "Chine", to: "Thaïlande", value: 3),'
        '(from: "États-Unis", to: "Mexique", value: 2.5)), labels: false)',
    )
    arrows = _arrows(svg)
    assert len(arrows) == 3
    assert min(length for _, length in arrows) > 12
    widths = [w for w, _ in arrows]
    assert max(widths) >= 3 * min(widths)


def test_a_sea_a_route_crosses_named_on_its_way():
    """A sea or an ocean a route crosses is named on itself, where the route crosses it
    (halfway from the place before to the place after), not where the route enters it."""
    svg = compile_svg('#map(routes: ((legend: "A", places: ("Séville", "océan Atlantique", "Rio de Janeiro")),))')
    (sea,) = [
        (float(x), float(y))
        for x, y in re.findall(
            r'<g transform="translate\(([-\d.]+) ([-\d.]+)\)"><path fill="#ffffff00"'
            r'[^<]*<g[^>]*><use[^>]*fill="#1f5a8f"',
            svg,
        )
    ]
    dots = sorted(
        float(y) for y in re.findall(r'<path fill="#d62f2f"[^>]*transform="translate\([\d.]+ ([\d.]+)\)', svg)
    )
    assert dots[0] + 15 < sea[1] < dots[-1] - 15  # well south of Seville, north of Rio


def test_a_routes_passages_ringed_their_names_apart():
    """The straits and the canal a route passes, too small to see on a world map: a ring at
    each, as waters' are, and every name apart (« détroit de Gibraltar » was written against
    « détroit de Malacca », east of the Mediterranean, with no mark for either)."""
    svg = compile_svg(
        '#map(cities: ("Shanghai", "Singapour", "Rotterdam", "Los Angeles"), routes: ((legend: "A", places:'
        ' ("Shanghai", "Singapour", "détroit de Malacca", "canal de Suez", "détroit de Gibraltar", "Rotterdam"),'
        ' by: "sea"), (legend: "B", places: ("Shanghai", "océan Pacifique", "Los Angeles"), by: "sea")))',
    )
    assert _rings(svg) >= 3
    labels = _labels(svg)
    assert len(labels) == 8
    assert _apart(labels)


@pytest.mark.parametrize("part", ["Afrique de l'Ouest", "Antilles", "Afrique de l'Est"])
def test_a_part_of_the_world_by_its_usual_name_is_a_flows_end(part):
    """A part of the world by the name lessons give it (« Afrique de l'Ouest », not CLDR's
    « Afrique occidentale »; « Antilles », the Caribbean) is a flow's end: the triangular trade
    lost a drawing to both."""
    body = f'#map(flows: ((from: "Europe de l\'Ouest", to: "{part}"),))'
    assert compile_svg(body).startswith("<svg")


def test_a_flow_from_a_continent_leaves_from_its_side_nearest():
    """A flow from "Europe" (a continent, a relief of the atlas) left from its name's spot,
    the middle of Russia, toward West Africa, its name written there: from its spot nearest the
    other end now, its name there (a region's arrow so already: its country nearest)."""
    (at,) = _query("read-flows", ('(from: "Europe", to: "Afrique de l\'Ouest", legend: "A")',), "r.from.at")
    x, y = at[0] / 100, at[1] / 100
    assert x < 15 and y < 50, (x, y)  # (its south-west: Iberia, France)


def test_a_flows_end_of_several_places_and_the_region_they_make():
    """A flow's end of several places is (places: (…), name: "…"): the region they make, its
    name written; several places without it said; the legend is the kind's."""
    gulf = compile_svg(
        '#map(flows: ((from: "India", to: (places: ("Saudi Arabia", "Kuwait"), name: "Gulf"), legend: "Oil"),))'
    )
    assert gulf.startswith("<svg")
    with pytest.raises(Refused, match=re.escape('to: (places: (…), name: "…")')):
        compile_svg('#map(flows: ((from: "India", to: ("Saudi Arabia", "Kuwait")),))')
    with pytest.raises(Refused, match='not "region"'):
        compile_svg('#map(flows: ((from: "India", to: (places: ("Kuwait",), region: "G")),))')
    with pytest.raises(Refused, match='not "kind"'):
        compile_svg('#map(flows: ((from: "India", to: "Kuwait", kind: "Oil"),))')


def test_a_heavy_map_drawn_within_a_figures_memory():
    """Notosaurus compiles a figure with 1 GB of address space at most: a map of the United
    States with three flows across the world took 830 MB at 1:10m, past it with the threads'
    reserve. Each point of an outline passed through a function of its own (`.map(q => …)`,
    `windows(2).filter(…)`), and Typst keeps some 300 bytes for each such call: tens of
    thousands of points, hundreds of megabytes. Written as loops, the same map in 180 MB: its
    peak, measured in a process of its own, kept under 300 MB (a regression to twice as much
    caught, not only one past Notosaurus's limit), and within that limit."""
    import subprocess
    import sys

    if not sys.platform.startswith("linux"):
        pytest.skip("a process's own peak, /proc/self/status's VmHWM: Linux's (CI's)")
    atlas_folder()  # (the atlas built, here: else skipped as every map's test, ATLAS_QUICK's job)
    flows = ", ".join(
        f'(from: "United States of America", to: "{to}", legend: "F")'
        for to in ("Europe", "East Asia", "Latin America")
    )
    point = '(at: "New York", icon: "harbor", legend: "P")'
    body = f'#map(countries: ("United States of America",), points: ({point},), flows: ({flows},))'
    script = (
        "import resource, sys\n"
        "resource.setrlimit(resource.RLIMIT_AS, (1024 ** 3, 1024 ** 3))\n"
        f"sys.path.insert(0, {str(ROOT / 'tests')!r})\n"
        "from atlas_typst import compile_svg\n"
        f"compile_svg({body!r})\n"
        # (its own peak, VmHWM: ru_maxrss keeps the parent's at the fork, pytest's hundreds of MB)
        "print([int(l.split()[1]) // 1024 for l in open('/proc/self/status') if l.startswith('VmHWM')][0])\n"
    )
    run = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stderr[-500:]
    assert int(run.stdout.split()[-1]) < 300, f"{run.stdout.split()[-1]} MB at its peak"


def _sea_pieces(ways: dict) -> list[int]:
    """Each node's piece of the sea ways (its connected component, by "a", joined passages
    included): the same number, the same sea."""
    adjacent, piece = ways["a"], [-1] * len(ways["p"])
    for start in range(len(piece)):
        if piece[start] >= 0:
            continue
        piece[start], todo = start, [start]
        while todo:
            node = todo.pop()
            for other in adjacent[node][0::2]:
                if piece[other] < 0:
                    piece[other] = start
                    todo.append(other)
    return piece


# The ports the sea ways leave off the open sea (test_the_open_seas_are_one_sea_every_port_on_it):
# at the far end of a lagoon whose outlet (a kilometre wide) no node sees through, and the open
# sea's nodes beyond SEA_PORT and SEA_OFF (open_ports: the others' ports taken on the open sea)
CUT_OFF = {
    *("Porto Alegre", "Canoas", "Novo Hamburgo", "Caxias do Sul", "Camaquã", "Bento Gonçalves"),  # the Lagoa dos Patos
    *("Ibadan", "Abeokuta"),  # inland, behind Lagos's lagoon
}


def test_the_open_seas_are_one_sea_every_port_on_it():
    """At 1:10m the sea ways were in 412 pieces: the Atlantic none with the Barents Sea, 61 ports
    cut off in their bays (Murmansk, Boston, Nuuk), the routes between them refused. Each node
    now tries the nearest in each direction however far (not only among its 500 nearest: deep
    in a fjord, all in it), and a cell keeps a node each side of a fjord's bend (one that sees
    none the cell kept). Every sea has nodes on the one open sea, every port too, but those
    behind an outlet whose bends the nodes, one a cell, don't see round:
    four waters (the Lincoln Sea, ice-bound north of Greenland beyond the open sea's grid; the
    Lagoa dos Patos and its ports; Seno Otway behind Patagonia's channels; Guba Gusinaya, a bay
    of Novaya Zemlya) and the ports up a river's mouth or in a lagoon (CUT_OFF)."""
    ways = read_data(atlas_folder() / "ways.cbor")
    piece = _sea_pieces(ways)
    sea = max(set(piece), key=piece.count)
    waters = read_data(atlas_folder() / "waters.cbor")
    known = {"Lincoln Sea", "Patos Lagoon", "Seno Otway", "Guba Gusinaya"}
    apart = [
        waters[i]["n"][0]
        for i, nodes in enumerate(ways["waters"])
        if nodes and not any(piece[n] == sea for n in nodes) and not known & set(waters[i]["n"])
    ]
    assert apart == [], apart
    cities = read_data(atlas_folder() / "atlas.cbor")["cities"]
    cut = {
        cities[i]["n"][0]
        for i, port in enumerate(ways["cities"])
        if port and not any(piece[n] == sea for n in port[2:])
    }
    assert cut <= CUT_OFF, cut - CUT_OFF
    for start, end in (("Murmansk", "Kara Sea"), ("Rotterdam", "Barents Sea"), ("Boston", "New York")):
        compile_svg(f'#map(routes: ((legend: "R", places: ("{start}", "{end}"), by: "sea"),))')
