"""The sea ways (tools/atlas.py: ways.cbor): nodes off the coasts and over the open sea, each
joined to the nearest it sees; the ports, the capes and the canals a route goes by; each
country's and each past state's nodes off its coast."""

import math
from typing import Any, NamedTuple

import numpy as np
import shapely
import shapely.affinity
from atlas_download import PASSAGES
from atlas_names import fold, in_languages, named, names, tagged
from atlas_shapes import SCALE, SLIVER, land_of, parts, ring_shapes
from shapely.ops import polylabel

# The sea ways (ways.cbor): what a map's routes go by. Nodes off the coasts and over the open
# sea, each joined to the nearest it sees (no land between) in each direction; a sea route is
# the shortest way through them, found when the map is drawn (lib.typ)
SEA_ISLAND = 0.05  # square degrees: a smaller island is no obstacle (a route may cross Malta)
SEA_OFF = 0.25  # degrees: a node this far off a coast's corner, in the middle of a channel narrower
SEA_CORNERS = 0.1  # degrees: the coasts simplified this much, their corners kept as nodes
SEA_GRID = 8  # degrees between the open sea's nodes
SEA_CELL = 0.3  # degrees: a cell of the nodes off the coasts and over the open sea (one a cell)
SEA_CHANNEL_CELL = 0.08  # degrees: a cell of the channels' nodes
SEA_CONES = 12  # directions a node is joined in: the nearest it sees in each
SEA_SEEN = 10  # nodes tried in each direction, the nearest first
SEA_PORT = 1  # degrees: a city this near a coast is a port, a country's or an island's nodes this near it
SEA_PASSAGE = 5  # degrees: a passage's point (a strait at sea, the Drake Passage) by its nearest node this near
# The canals a route may go through, only when it names them (Vasco da Gama never did): their
# names, and their ends as the atlas's cities (by their English name, folded) and countries
CANALS = [
    (
        ("canal de Suez", "Suez Canal", "Sueskanal", "Suezkanal", "canale di Suez"),
        (("EGY", "port said"), ("EGY", "suez")),
    ),
    (
        ("canal de Panama", "Panama Canal", "Panamakanal", "canale di Panama", "canal de Panamá"),
        (("PAN", "colon"), ("PAN", "panama")),
    ),
]
CAPES = "ne_10m_geography_regions_points.geojson"  # capes (Good Hope, Horn) as points, named in many languages


def _east(dx):
    """A longitude's difference, the short way round (the Pacific crossed, not the world)."""
    return (dx + 180) % 360 - 180


# A distance or a direction compared, sorted or cut into cones as a whole number of billionths
# (of a degree, of a cone): numpy's cos, arctan2 and hypot differ in their last bits from one
# processor's instructions to another's (AVX2, AVX-512), and its default sort orders equal
# values differently; two nodes as far (two at the same place, two mirrored) then go by their
# number, a direction a hair off a cone's edge into the cone its rounded value is in, on every
# machine the same (CI's ways.cbor had 20 ports' nodes other than a laptop's: ties of the
# nearest nodes ordered by each processor's sort); only a value within a last bit of half a
# billionth could still round two ways, none systematically
EXACT = 1e9


def _exact(values):
    """Values rounded to EXACT's billionths, as whole numbers: what ties are decided on."""
    return np.rint(np.asarray(values, dtype=float) * EXACT).astype(np.int64)


def _cones(ex, ey):
    """Each direction's cone (SEA_CONES of them, from the west, counterclockwise), its angle
    rounded first: one on a cone's edge (due east, due north) in the same cone everywhere."""
    turns = _exact((np.arctan2(ey, ex) + math.pi) / (2 * math.pi) * SEA_CONES)
    return (turns // int(EXACT)) % SEA_CONES


NAME_INSIDE = 0.6  # a country's name point: among its points this far inside, of its farthest's


def name_point(land):
    """Where a land's name goes: of its points nearly as far inside as its farthest (NAME_INSIDE
    of it), the nearest its middle. The farthest alone jumps from one wide part to another as
    a coast changes a little (Ukraine's, its land less the Dnieper's reservoirs, to its west;
    Italy's, less its lakes, into a frame on Corsica)."""
    deepest = polylabel(land, tolerance=0.05)
    far = shapely.distance(deepest, land.exterior)
    middle = land.centroid
    x0, y0, x1, y1 = land.bounds
    step = max(far / 2, 0.05)
    grid = shapely.points(
        [
            (x0 + i * step, y0 + j * step)
            for i in range(int((x1 - x0) / step) + 1)
            for j in range(int((y1 - y0) / step) + 1)
        ]
    )
    shapely.prepare(land)
    inside = grid[shapely.contains(land, grid)]
    deep = inside[shapely.distance(inside, land.boundary) >= NAME_INSIDE * far] if len(inside) else inside
    if not len(deep):
        return deepest
    return min(deep, key=lambda q: q.distance(middle))


def seaways(world: dict, marine: list, relief: list, points: dict, *layers: dict) -> dict:
    """The sea ways: the nodes ("p"), each one's neighbours and how far ("a": node, distance,
    …, in hundredths of a degree, a degree of longitude shortened by its latitude's cosine);
    for each city a port ("cities": where it meets the sea, then its nodes, or null), for each
    country its point (polylabel's) and the nodes off its coast, for each water ("waters",
    waters.cbor's order) and each island, peninsula or coast ("reliefs") the nodes in or by
    it, the capes, the canals (CANALS). With the past's `layers` (each a year's states), each
    state's nodes off its coast too, as a country's ("past": by year, then by code; the
    history package's, out of ways.cbor)."""
    land = land_of([ring for c in world["countries"].values() for ring in c["r"]])
    closed = closed_passages(marine, land)
    obstacles = sea_obstacles(land, closed)
    sea = sea_land(obstacles)
    # (each water's area: none for a lake, nor for a passage's point)
    water_areas = [None if w["lake"] or not w["r"] else land_of(w["r"]) for w in marine]
    nodes, adjacent, joined = sea_edges(sea, sea_nodes(sea, obstacles, marine, water_areas), closed)
    node_points = shapely.points(nodes)
    ways = SeaNodes(nodes, np.array(nodes), node_points, shapely.STRtree(node_points))
    countries = country_ways(world, sea, ways)
    # A past year's states: the nodes off their coasts, as today's countries' (a sea route from
    # France in 1914); none for a state with no coast (Switzerland)
    past = {str(layer["year"]): state_ways(layer, sea, ways) for layer in layers}
    places = [(c["x"] / SCALE, c["y"] / SCALE) for c in world["cities"]]
    cities = open_ports(ports(sea, ways, places), places, ways, adjacent)
    waters_nodes = water_ways(marine, water_areas, ways)
    reliefs_nodes = [by(sea, ways, land_of(r["r"]))[0] if r["c"] == "land" else [] for r in relief]
    capes = cape_ways(points, sea, ways)
    canals = canal_ways(world, cities)
    return {
        "p": [[round(x * SCALE), round(y * SCALE)] for x, y in nodes],
        "a": adjacent,
        "cities": cities,
        "countries": countries,
        "waters": waters_nodes,
        "reliefs": reliefs_nodes,
        "capes": capes,
        "canals": canals,
        "joined": joined,
    } | ({"past": past} if layers else {})


def closed_passages(marine: list, land) -> list:
    """The passages the land closes (`seaways`), each its water's two largest pieces."""
    # The passages the land closes: a strait narrower than the atlas's hundredth of a degree, its
    # shores joined by their points' rounding (the Bosporus, some 700 m wide at 1:10m: the Black
    # Sea a lake, Odessa inland). A passage (PASSAGES) whose water the land cuts in pieces: the
    # sea beyond it kept a sea (not a lake filled), its two largest pieces joined (sea_edges)
    passage_names = {fold(n) for english, more in PASSAGES for n in (english, *more)}
    closed = []
    for w in marine:
        if w["lake"] or not w["r"] or not any(fold(n) in passage_names for n in w["n"]):
            continue
        water = land_of(w["r"])
        pieces = sorted((g for g in parts(water.difference(land)) if g.geom_type == "Polygon"), key=lambda g: -g.area)
        if len(pieces) >= 2 and pieces[1].area >= water.area * 0.05:
            closed.append(pieces[:2])
    return closed


def sea_obstacles(land, closed: list) -> list:
    """The land's polygons the sea ways go round (SEA_ISLAND at least), their holes a closed
    passage leads into kept."""
    beyond = [piece for pair in closed for piece in pair]

    def open_sea_holes(g) -> list:
        """A land's holes a closed passage leads into (the Black Sea): seas, not lakes."""
        return [hole for hole in g.interiors if any(shapely.Polygon(hole).intersects(p) for p in beyond)]

    return [
        shapely.Polygon(g.exterior, open_sea_holes(g))
        for g in parts(land)
        if g.geom_type == "Polygon" and g.area >= SEA_ISLAND
    ]


class SeaLand(NamedTuple):
    """The land the sea ways go round (`sea_land`): on a cylinder, prepared (`wrapped`), its
    boundary (`coastline`), its coasts in short lines (`coasts`) and their STRtree (`tree`)."""

    wrapped: Any
    coastline: Any
    coasts: list
    tree: Any


class SeaNodes(NamedTuple):
    """The sea ways' nodes once joined (`sea_edges`): their points in degrees (`nodes`), as an
    array (`xy`), as shapely's points (`points`) and in an STRtree of them (`tree`: an area's
    near nodes found among those around it, not all the world's)."""

    nodes: list
    xy: Any
    points: Any
    tree: Any


def sea_land(obstacles: list) -> SeaLand:
    """The obstacles on a cylinder, their coasts cut in short lines (`SeaLand`)."""
    whole = shapely.union_all(obstacles)
    # The land on a cylinder: a way across the 180th meridian sees what lies beyond
    wrapped = shapely.union_all([shapely.affinity.translate(whole, dx) for dx in (-360, 0, 360)])
    shapely.prepare(wrapped)
    coasts = [
        shapely.LineString(cs[i : i + 17])
        for g in parts(wrapped)
        for ring in (g.exterior, *g.interiors)
        for cs in [list(ring.coords)]
        for i in range(0, len(cs) - 1, 16)
    ]
    return SeaLand(wrapped, wrapped.boundary, coasts, shapely.STRtree(coasts))


def blocked(sea: SeaLand, segments: list) -> "np.ndarray":
    """Whether each segment ((x, y), (x, y)) crosses a coast."""
    out = np.zeros(len(segments), bool)
    if segments:
        out[sea.tree.query(shapely.linestrings(segments), predicate="intersects")[0]] = True
    return out


def across(sea: SeaLand, rays: list) -> "np.ndarray":
    """How far each ray (x, y, its direction) goes over the sea, up to 2 SEA_OFF (inf)."""
    eps = 0.005
    lines = shapely.linestrings(
        [[(x + nx * eps, y + ny * eps), (x + nx * 2 * SEA_OFF, y + ny * 2 * SEA_OFF)] for x, y, nx, ny in rays]
    )
    far = np.full(len(rays), np.inf)
    ray_i, coast_i = sea.tree.query(lines, predicate="intersects")
    if len(ray_i):
        hits = shapely.intersection(lines[ray_i], np.array(sea.coasts, dtype=object)[coast_i])
        np.minimum.at(far, ray_i, shapely.distance(shapely.points([rays[i][:2] for i in ray_i]), hits))
    return far


def outward(g) -> list:
    """A polygon's points, each with its direction away from it, and whether it is a corner."""
    ring = list(g.exterior.coords)[:-1]
    if not g.exterior.is_ccw:
        ring = ring[::-1]
    out = []
    for i in range(len(ring)):
        (x0, y0), (x1, y1), (x2, y2) = ring[i - 1], ring[i], ring[(i + 1) % len(ring)]
        la, lb = math.hypot(x1 - x0, y1 - y0) or 1, math.hypot(x2 - x1, y2 - y1) or 1
        nx, ny = (y1 - y0) / la + (y2 - y1) / lb, -(x1 - x0) / la - (x2 - x1) / lb
        length = math.hypot(nx, ny)
        if length > 1e-9:
            out.append((x1, y1, nx / length, ny / length, (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1) < 0))
    return out


def inward(g) -> list:
    """A sea's points within a land (its hole: the Black Sea), each with its direction into
    it, and whether it is a corner (the sea inside: outward's turned round)."""
    return [(x, y, -nx, -ny, not corner) for x, y, nx, ny, corner in outward(g)]


def sea_nodes(sea: SeaLand, obstacles: list, marine: list, water_areas: list) -> list:
    """The sea ways' nodes, in degrees: off the coasts' corners, in the channels, in the open
    sea, one a cell, and in each water no other is in."""
    # (the seas a land holds, a closed passage's: their coasts as the others')
    held_seas = [shapely.Polygon(hole) for g in obstacles for hole in g.interiors]
    found = []
    # The coasts' corners, a little off (less where the water is narrower)
    corners = [
        p[:4]
        for g in obstacles
        if g.simplify(SEA_CORNERS).geom_type == "Polygon"
        for p in outward(g.simplify(SEA_CORNERS))
        if p[4]
    ] + [
        p[:4]
        for g in held_seas
        if g.simplify(SEA_CORNERS).geom_type == "Polygon"
        for p in inward(g.simplify(SEA_CORNERS))
        if p[4]
    ]
    for (x, y, nx, ny), h in zip(corners, across(sea, corners), strict=True):
        found.append((x + nx * min(SEA_OFF, h / 2), y + ny * min(SEA_OFF, h / 2), False))
    # The channels narrower than 2 SEA_OFF (a strait, the Bosporus): a node in their middle
    shores = [p[:4] for g in obstacles for p in outward(g)] + [p[:4] for g in held_seas for p in inward(g)]
    for (x, y, nx, ny), h in zip(shores, across(sea, shores), strict=True):
        if h < 2 * SEA_OFF:
            found.append((x + nx * h / 2, y + ny * h / 2, True))
    kept = ~shapely.contains(sea.wrapped, shapely.points([(x, y) for x, y, _ in found]))
    found = [f for f, k in zip(found, kept, strict=True) if k]
    # The open sea, a degree from any coast at least
    grid = []
    for y in range(-76, 84, SEA_GRID):
        step = SEA_GRID / max(math.cos(math.radians(y)), 0.25)
        grid += [(-180 + i * step, y) for i in range(math.ceil(360 / step))]
    open_sea = shapely.distance(sea.wrapped, shapely.points(grid)) > 1
    found += [(x, y, False) for (x, y), k in zip(grid, open_sea, strict=True) if k]
    # One node a cell, smaller in the channels, among those that see each other (a fjord's
    # bend: a node on each side of it, else neither sees past it); where ways.cbor keeps it
    # (to its hundredth of a degree: what is seen from there is seen from where it is drawn),
    # off the land still
    nodes = one_a_cell(sea, found)
    nodes = [
        n for n, inland in zip(nodes, shapely.contains(sea.wrapped, shapely.points(nodes)), strict=True) if not inland
    ]

    # Each sea, strait or gulf with a node in it (a strait narrower than the channels' cells,
    # the Bosporus): its name's place
    # (a passage's point, no area: its nearest node, water_ways)
    for w, area in zip(marine, water_areas, strict=True):
        if area is not None and w["at"] and not shapely.contains(area, shapely.points(nodes)).any():
            x, y = w["at"][0][0] / SCALE, w["at"][0][1] / SCALE
            if not sea.wrapped.contains(shapely.Point(x, y)):
                nodes.append((round(_east(x) * SCALE) / SCALE, y))
    return nodes


def one_a_cell(sea: SeaLand, found: list) -> list:
    """The nodes found (x, y, in a channel), rounded to ways.cbor's hundredth of a degree, one
    a cell (SEA_CELL, SEA_CHANNEL_CELL in a channel) among those that see each other: a node
    left out when one already kept in its cell is seen from it, kept when none is (the cell
    across a fjord's bend: a node each side)."""
    cells: dict = {}
    for x, y, narrow in found:
        cell = SEA_CHANNEL_CELL if narrow else SEA_CELL
        key = (narrow, round(_east(x) / cell), round(y / cell))
        cells.setdefault(key, []).append((round(_east(x) * SCALE) / SCALE, round(y * SCALE) / SCALE))
    kept = {key: [points[0]] for key, points in cells.items()}
    # (the cells' r-th nodes at once, each against those its cell kept before it)
    for r in range(1, max(map(len, cells.values()), default=0)):
        pairs = [(key, q) for key, points in cells.items() if len(points) > r for q in kept[key]]
        hidden: dict = {}
        for (key, _), b in zip(pairs, blocked(sea, [[cells[key][r], q] for key, q in pairs]), strict=True):
            hidden[key] = hidden.get(key, True) and bool(b)
        for key, all_hidden in hidden.items():
            if all_hidden and cells[key][r] not in kept[key]:
                kept[key].append(cells[key][r])
    return [p for points in kept.values() for p in points]


def toward(sea: SeaLand, nodes: list, sources: list, limit: float = 60) -> list:
    """For each point, the nodes it sees, the nearest in each direction: (node, distance)."""
    nodes_xy = np.array(nodes)
    segments, meta = [], []
    for i, (x, y) in enumerate(sources):
        # (the nodes within the limit's latitudes alone measured: one further north or south
        # is further than the limit)
        band = np.flatnonzero(np.abs(nodes_xy[:, 1] - y) <= limit)
        dx = _east(nodes_xy[band, 0] - x)
        ex, ey = dx * np.cos(np.radians((nodes_xy[band, 1] + y) / 2)), nodes_xy[band, 1] - y
        d = np.hypot(ex, ey)
        far = _exact(d)
        # Each direction's SEA_SEEN nearest within the limit, however far: not only among the
        # nearest of all (a node deep in a fjord, its nearest hundreds all in it, saw nothing
        # off its mouth)
        # (those within the limit sorted alone: the same order, a stable sort's, as all sorted;
        # as far, by their number)
        near = np.flatnonzero((far > 0) & (d <= limit))
        order = near[np.argsort(far[near], kind="stable")]
        # (the direction of those alone)
        in_cone = _cones(ex[order], ey[order])
        # (each one's rank in its direction: its place among its cone's, nearest first)
        by_cone = np.argsort(in_cone, kind="stable")
        starts = np.searchsorted(in_cone[by_cone], in_cone[by_cone], side="left")
        rank = np.empty(len(order), int)
        rank[by_cone] = np.arange(len(order)) - starts
        seen = rank < SEA_SEEN
        for k, c in zip(order[seen], in_cone[seen], strict=True):
            j = band[k]
            segments.append([(x, y), (x + dx[k], nodes_xy[j, 1])])
            meta.append((i, int(j), int(c), int(far[k]), float(d[k])))
    best: dict = {}
    # (each cone's nearest seen; as far, the first: the lowest number)
    for (i, j, c, key, d), b in zip(meta, blocked(sea, segments), strict=True):
        if not b and ((i, c) not in best or key < best[(i, c)][0]):
            best[(i, c)] = (key, j, d)
    out: list = [[] for _ in sources]
    for (i, _), (_, j, d) in sorted(best.items()):
        out[i].append((j, d))
    return out


def apart(a, b) -> float:
    """How far two points are, as the sea ways measure it (a degree of longitude shortened)."""
    return math.hypot(_east(b[0] - a[0]) * math.cos(math.radians((a[1] + b[1]) / 2)), b[1] - a[1])


def sea_edges(sea: SeaLand, nodes: list, closed: list) -> tuple[list, list, list]:
    """The nodes joined to the others (renumbered), each one's neighbours and how far
    (ways.cbor's "a"), the closed passages' ways through (its "joined")."""
    edges = {}
    for i, seen_from in enumerate(toward(sea, nodes, nodes)):
        for j, d in seen_from:
            edges[(min(i, j), max(i, j))] = d

    # A closed passage's two pieces joined: each its nearest node that sees it, a way through
    # (over the land the map draws: ways.cbor's "joined", as a canal's)
    joined = []
    for pair in closed:
        ends = []
        for piece in pair:
            q = piece.representative_point()
            near = sorted(range(len(nodes)), key=lambda j: int(_exact(apart(nodes[j], (q.x, q.y)))))[:SEA_SEEN]
            free = [j for j, b in zip(near, blocked(sea, [[nodes[j], (q.x, q.y)] for j in near]), strict=True) if not b]
            if free:
                ends.append(free[0])
        if len(ends) == 2 and ends[0] != ends[1]:
            edges[(min(ends), max(ends))] = apart(nodes[ends[0]], nodes[ends[1]])
            joined.append((min(ends), max(ends)))
    # The nodes joined to the others only (an island's bay seeing nothing left out)
    linked = sorted({i for pair in edges for i in pair})
    number = {old: new for new, old in enumerate(linked)}
    joined = [[number[i], number[j]] for i, j in joined]
    nodes = [nodes[i] for i in linked]
    adjacent: list = [[] for _ in nodes]
    for (i, j), d in sorted(edges.items()):
        adjacent[number[i]] += [number[j], round(d * SCALE)]
        adjacent[number[j]] += [number[i], round(d * SCALE)]
    return nodes, adjacent, joined


def port(sea: SeaLand, xy: tuple[float, float]) -> list | None:
    """Where a place by the sea meets it (off its coast), then the nodes seen from there."""
    point = shapely.Point(xy)
    if sea.wrapped.contains(point):
        coast = shapely.ops.nearest_points(sea.wrapped.boundary, point)[0]
        far = coast.distance(point)
        if far > SEA_PORT:
            return None
        ux, uy = (coast.x - point.x) / (far or 1), (coast.y - point.y) / (far or 1)
        xy = (coast.x + ux * 0.02, coast.y + uy * 0.02)
    return [round(xy[0] * SCALE), round(xy[1] * SCALE)]


def ports(sea: SeaLand, ways: SeaNodes, places: list) -> list:
    at = [port(sea, xy) for xy in places]
    starts = [(x / SCALE, y / SCALE) for x, y in (a for a in at if a)]
    seen_from = iter(toward(sea, ways.nodes, starts, limit=10))
    out = []
    for a in at:
        if a is None:
            out.append(None)
            continue
        seen = [j for j, _ in next(seen_from)]
        if not seen:  # in a river's mouth narrower than the nodes see: the nearest nodes
            x, y = a[0] / SCALE, a[1] / SCALE
            d = np.hypot(_east(ways.xy[:, 0] - x) * math.cos(math.radians(y)), ways.xy[:, 1] - y)
            seen = [int(j) for j in np.argsort(_exact(d), kind="stable")[:3] if d[j] <= SEA_PORT]
        out.append([*a, *seen] if seen else None)
    return out


def open_ports(found: list, places: list, ways: SeaNodes, adjacent: list) -> list:
    """Ports on the open sea: one whose nodes lie only in a basin the open sea's don't reach (a
    lagoon, a river's mouth narrower than the nodes see through: Lagos's, Porto Alegre's on the
    Lagoa dos Patos, Leeds's on the Humber, at 1:10m) taken on the open sea instead, at its node
    nearest the place: a coast within SEA_PORT, its nodes SEA_OFF off it, as 0.22's were at 1:50m
    (such a basin land, the port off the outer coast); none that near: left as it was."""
    piece = np.array(sea_pieces(adjacent))
    sea = np.bincount(piece).argmax()
    open_nodes = np.flatnonzero(piece == sea)
    out = []
    for (x, y), found_port in zip(places, found, strict=True):
        if found_port is None or any(piece[n] == sea for n in found_port[2:]):
            out.append(found_port)
            continue
        xy = ways.xy[open_nodes]
        d = np.hypot(_east(xy[:, 0] - x) * math.cos(math.radians(y)), xy[:, 1] - y)
        j = int(np.argmin(_exact(d)))
        if d[j] > SEA_PORT + SEA_OFF:
            out.append(found_port)
            continue
        node = int(open_nodes[j])
        out.append([round(ways.xy[node, 0] * SCALE), round(ways.xy[node, 1] * SCALE), node])
    return out


def sea_pieces(adjacent: list) -> list[int]:
    """Each node's piece of the sea ways (its connected component, joined passages included):
    the same number, the same sea."""
    piece = [-1] * len(adjacent)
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


def by(sea: SeaLand, ways: SeaNodes, area) -> tuple[list[int], list | None]:
    """The nodes within SEA_PORT of an area (a country, an island), no port; none there (an
    island in the open sea, the nodes a few degrees off: Guam, Réunion), a port off its
    coast, as a city's, and the nodes seen from there. An area with no coast (Switzerland):
    neither."""
    found = sorted(int(i) for i in ways.tree.query(area, predicate="dwithin", distance=SEA_PORT))
    if found:
        return found, None
    points = [(x, y) for g in parts(area) if g.geom_type == "Polygon" for x, y in g.exterior.coords[:-1]]
    # (its points on the coast, or at sea: an island too small to be in the seaways' way)
    at = shapely.points(points) if points else np.array([])
    on_coast = shapely.dwithin(at, sea.coastline, 0.02) | ~shapely.contains(sea.wrapped, at) if points else []
    coast = [q for q, c in zip(points, on_coast, strict=True) if c]
    # (a few points round it, its sides: the port the one seeing the most)
    seen = [p for p in ports(sea, ways, coast[:: max(1, len(coast) // 8)]) if p]
    if not seen:
        return [], None
    return sorted({j for p in seen for j in p[2:]}), max(seen, key=len)


def coastal(sea: SeaLand, area, others: list) -> bool:
    """Whether a land (a country, a past state) has a coast: its outline on the sea ways' land's
    (the land a lake, the Caspian, is filled in: no coast), or that far from it across land no
    other state holds (a strip of the coast left to none, narrower than SLIVER twice: French
    Senegal's in 1866), or itself at sea (an island too small to be in the sea ways' way).
    Never how near the sea it is: Austria, some 50 km from the Gulf of Trieste, has no coast;
    Monaco's, Bosnia's at Neum, Jordan's at Aqaba, a few kilometres, are coasts. `others` the
    other states (of today, or of the same year)."""
    if not shapely.covers(sea.wrapped, area):
        return True
    near = sea.tree.query(area, predicate="dwithin", distance=2 * SLIVER)
    if not len(near):
        return False
    x0, y0, x1, y1 = area.bounds
    # (the coast another holds, to a tenth of the data's hundredth of a degree: a neighbour's
    # coast its own, never this one's)
    held = [shapely.clip_by_rect(o, x0 - 1, y0 - 1, x1 + 1, y1 + 1) for o in others]
    free = shapely.union_all([sea.coasts[i] for i in near]).difference(shapely.union_all(held).buffer(0.1 / SCALE))
    return not free.is_empty and shapely.distance(area, free) <= 2 * SLIVER


def coastal_areas(sea: SeaLand, areas: dict) -> set:
    """The codes of the areas (`areas`: each code's land) with a coast (`coastal`)."""
    codes = list(areas)
    tree = shapely.STRtree([areas[c] for c in codes])
    return {
        code
        for code in codes
        if coastal(
            sea,
            areas[code],
            [
                areas[codes[j]]
                for j in tree.query(areas[code], predicate="dwithin", distance=2 * SLIVER)
                if codes[j] != code
            ],
        )
    }


def country_ways(world: dict, sea: SeaLand, ways: SeaNodes) -> dict:
    """Each country's point and the nodes off its coast (`seaways`' "countries")."""
    # Countries: where a route or a flow from them is drawn from (their largest part's
    # inmost point), the nodes off their coast
    countries = {}
    # (the lakes a map draws: a country's point, where its name goes, never on one of them: the
    # Dnieper's reservoirs, at 1:10m, took Ukraine's name off a map of Europe)
    drawn_lakes = land_of([r for lake in world.get("lakes", []) for r in lake.get("r", [])])
    areas = {code: shapely.union_all(ring_shapes(c["r"])) for code, c in world["countries"].items()}
    # (a country with no coast, none: within SEA_PORT of the sea's nodes is no coast, Austria's)
    by_sea = coastal_areas(sea, areas)
    for code, c in sorted(world["countries"].items()):
        shapes = ring_shapes(c["r"])
        polygons = [g for s in shapes for g in parts(s) if g.geom_type == "Polygon"]
        if not polygons:
            raise ValueError(f"{code}: no land in its outline ({len(c['r'])} rings: {str(c['r'])[:300]})")
        largest = max(polygons, key=lambda g: g.area)
        dry = [g for g in parts(largest.difference(drawn_lakes)) if g.geom_type == "Polygon"]
        inmost = name_point(max(dry, key=lambda g: g.area) if dry else largest)
        seen, way_in = by(sea, ways, areas[code]) if code in by_sea else ([], None)
        countries[code] = {"at": [round(inmost.x * SCALE), round(inmost.y * SCALE)], "s": seen}
        if way_in:  # (an island in the open sea: routes go to it)
            countries[code]["p"] = way_in
    return countries


def state_ways(layer: dict, sea: SeaLand, ways: SeaNodes) -> dict:
    """A past year's states, each the nodes off its coast (`seaways`' "past")."""
    states = {}
    shapes = {code: ring_shapes(c["r"]) for code, c in layer["countries"].items()}
    areas = {code: shapely.union_all(s) for code, s in shapes.items() if s}
    by_sea = coastal_areas(sea, areas)
    for code in sorted(layer["countries"]):
        seen, way_in = by(sea, ways, areas[code]) if code in by_sea else ([], None)
        if seen:
            states[code] = {"s": seen} | ({"p": way_in} if way_in else {})
    return states


def water_ways(marine: list, water_areas: list, ways: SeaNodes) -> list:
    """Each water's nodes, in waters.cbor's order (`seaways`' "waters")."""
    waters_nodes = []
    for w, area in zip(marine, water_areas, strict=True):
        inside = [] if area is None else [int(i) for i in np.flatnonzero(shapely.contains(area, ways.points))]
        # A strait narrower than the coasts drawn (Gibraltar's at this scale), a passage's point:
        # the nearest node within SEA_PORT (none for a sea within the land, the Caspian: no way
        # by sea goes there)
        if not w["lake"] and not inside and w["at"]:
            x, y = w["at"][0][0] / SCALE, w["at"][0][1] / SCALE
            d = np.hypot(_east(ways.xy[:, 0] - x) * math.cos(math.radians(y)), ways.xy[:, 1] - y)
            inside = [int(np.argmin(_exact(d)))] if d.min() <= (SEA_PORT if w["r"] else SEA_PASSAGE) else []
        waters_nodes.append(inside)
    return waters_nodes


def cape_ways(points: dict, sea: SeaLand, ways: SeaNodes) -> list:
    """The capes by the sea, each its port (`seaways`' "capes")."""
    capes = []
    cape_features = [f for f in points["features"] if f["properties"]["featurecla"] == "cape"]
    at_sea = ports(sea, ways, [tuple(f["geometry"]["coordinates"]) for f in cape_features])
    for f, at in zip(cape_features, at_sea, strict=True):
        p = f["properties"]
        if at:
            all_names = names(p, p["name"], p.get("name_alt") or "")
            x, y = f["geometry"]["coordinates"]
            cape = named(all_names, {"x": round(x * SCALE), "y": round(y * SCALE), "s": at})
            capes.append(tagged(cape, in_languages(p)))
    return capes


def canal_ways(world: dict, cities: list) -> list:
    """The canals (CANALS), each its ends' ports and places (`seaways`' "canals")."""
    by_name = {(c["c"], k): i for i, c in enumerate(world["cities"]) for k in c["k"]}
    canals = []
    for canal_names, ends in CANALS:
        at = [world["cities"][by_name[end]] for end in ends]
        canals.append(
            named(
                list(canal_names),
                {"ends": [cities[by_name[end]] for end in ends], "xy": [[c["x"], c["y"]] for c in at]},
            )
        )
    return canals
