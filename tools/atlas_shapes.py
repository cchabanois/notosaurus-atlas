"""Shapes as the atlas stores them (tools/atlas.py): simplified (alone, or neighbours together,
their borders shared), on its grid (hundredths of a degree: SCALE), joined across the 180th
meridian, their extents and the places their names go, a wide frame's coarse outlines."""

import math

import numpy as np
import shapely
import shapely.affinity
from shapely.ops import polylabel

TOLERANCE = 0.03  # degrees: a point closer than this to the line it would cut away goes
SMALLEST = 0.02  # square degrees: smaller islands left out, unless they are the country itself
SCALE = 100  # coordinates kept as integers, in hundredths of a degree (about 1 km)
NEAR = 3  # degrees: a country's rings this near its largest one are framed with it (Corsica, not the Canaries)
SLIVER = 0.03  # degrees: land left to none thinner than twice this, along a coast, is no state's border


def simplified(points: list, tolerance: float) -> list:
    """Douglas-Peucker: the points a line keeps when those nearer than `tolerance` to the
    chord between its ends go (a ring's ends both kept)."""
    if len(points) < 3:
        return points
    (x0, y0), (x1, y1) = points[0], points[-1]
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    far, at = 0.0, 0
    for i, (x, y) in enumerate(points[1:-1], start=1):
        d = abs(dy * x - dx * y + x1 * y0 - y1 * x0) / length if length else math.hypot(x - x0, y - y0)
        if d > far:
            far, at = d, i
    if far <= tolerance:
        return [points[0], points[-1]]
    return simplified(points[: at + 1], tolerance)[:-1] + simplified(points[at:], tolerance)


def area(ring: list) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1], strict=True))) / 2


def outline(geometry: dict, simplified_already: bool = False, neighbours=None, one_piece: bool = True) -> list:
    """A country's outer rings, simplified (unless `simplified_already`: finer_countries' are,
    together), its tiny islands left out (all of them kept for an island country, its largest at
    least). A ring the simplification makes cross itself (Iceland's fjords at 1:10m) simplified
    again keeping its shape valid. A tiny part that shares a border with one of `neighbours` (the
    borders of the others it was simplified with) is no island: kept, an exclave (left out, a hole no
    one's: Schwarzburg-Rudolstadt's Frankenhausen in 1815). `one_piece`: its rings across the
    180th meridian brought to one side (`one_side`), as a place framed is; not a land no one
    holds, across the whole world, never framed (its European parts moved by 360°)."""
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    found = [polygon[0] for polygon in polygons if polygon and polygon[0]]
    rings = one_side(found) if one_piece else found
    if not rings:
        return []
    largest = max(area(r) for r in rings)
    kept = []
    # (a border with `neighbours` sought where the ring is, before one_side moves it by 360°: the
    # land left to none, across the whole world, its European parts moved)
    for ring, where in zip(rings, found, strict=True):
        if area(ring) < SMALLEST and area(ring) < largest and not borders(where, neighbours):
            continue
        if simplified_already:
            points = ring if ring[0] == ring[-1] else [*ring, ring[0]]
        else:
            # The ring split at its farthest point from its start: both halves simplified
            far = max(range(len(ring)), key=lambda i: math.hypot(ring[i][0] - ring[0][0], ring[i][1] - ring[0][1]))
            points = simplified(ring[: far + 1], TOLERANCE)[:-1] + simplified(ring[far:], TOLERANCE)
            if len(points) >= 4 and not shapely.Polygon(points).is_valid:
                kept_shape = shapely.Polygon(ring).simplify(TOLERANCE, preserve_topology=True)
                points = list(kept_shape.exterior.coords) if kept_shape.geom_type == "Polygon" else []
        if len(points) >= 4:
            # (on the grid, kept valid: a ring the rounding flattens, a few points to and fro, none)
            kept += [ints(r) for r in on_grid(shapely.Polygon(points))]
    return kept


def borders(ring: list, neighbours) -> bool:
    """Whether a ring (in degrees) shares a border with one of `neighbours` (the others'
    borders, their outlines' lines, or None): a line of theirs, not a point."""
    if not neighbours:
        return False
    polygon = shapely.Polygon(ring)
    # (each one's border alone, cut to a frame a little larger than the ring: their land
    # joined, all of it, filled small holes, a tiny part in one bordering none (Baarle-Hertog in
    # 1972), and took a minute, the land left to none's neighbours every state)
    x0, y0, x1, y1 = polygon.bounds
    frame = (x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1)
    near = [shapely.clip_by_rect(n, *frame) for n in neighbours if shapely.intersects(n, shapely.box(*frame))]
    return any(polygon.boundary.intersection(n).length > 0 for n in near)


def one_side(rings: list) -> list:
    """Rings across the 180th meridian (Russia's far east, the Aleutians, Fiji): the smaller
    side moved by 360° to the larger's, the place in one piece (its frame not the whole world)."""
    if rings and max(x for r in rings for x, _ in r) - min(x for r in rings for x, _ in r) > 300:
        east = sum(area(r) for r in rings if sum(x for x, _ in r) > 0)
        west = sum(area(r) for r in rings if sum(x for x, _ in r) < 0)
        move = (lambda x: x - 360) if east < west else (lambda x: x + 360)
        rings = [[[move(x), y] for x, y in r] if (sum(x for x, _ in r) > 0) == (east < west) else r for r in rings]
    return rings


def extent(geometry) -> tuple[float, float, float, float]:
    """A geometry's bounds (degrees) on one side of the 180th meridian (one_side's): Alaska's,
    its Aleutians west of -180°, not the whole world's width (shapely's bounds, -179° to 180°)."""
    rings = one_side([list(g.exterior.coords) for g in parts(geometry) if g.geom_type == "Polygon"])
    if not rings:
        return geometry.bounds
    xs = [x for r in rings for x, _ in r]
    ys = [y for r in rings for _, y in r]
    return (min(xs), min(ys), max(xs), max(ys))


def on_side(x: float, frame: list[int]) -> float:
    """A longitude (degrees) on its frame's side of the 180th meridian: moved by 360° when the
    frame lies across it on the other side (one_side's: the Bering Sea's frame west of -180°, a
    point of its part east of 180° moved there too); a point already within it, never."""
    (left, _, right, _) = frame
    if x * SCALE < left - 180 * SCALE:
        return x + 360
    if x * SCALE > right + 180 * SCALE:
        return x - 360
    return x


def box(rings: list) -> list[int]:
    xs = [x for ring in rings for x, _ in ring]
    ys = [y for ring in rings for _, y in ring]
    return [min(xs), min(ys), max(xs), max(ys)]


def main_rings(rings: list) -> list:
    """The rings a country's map frames: its largest and those near it (France with Corsica,
    not French Guiana nor Réunion)."""
    (x0, y0, x1, y1) = box([max(rings, key=area)])

    def gap(ring: list) -> int:  # how far its box is from the largest's, on either axis
        (a0, b0, a1, b1) = box([ring])
        return max(a0 - x1, x0 - a1, b0 - y1, y0 - b1, 0)

    return [r for r in rings if gap(r) <= NEAR * SCALE]


COARSE_TOLERANCE = 0.15  # degrees: a wide frame's outlines simplified by this (0.4: Norway and Asia angular)
COARSE_SPECK = 0.25  # square degrees: smaller islands left out of a wide frame's outline (not a country's largest)
DETAIL = 400  # a place's extent over this: the least its drawing keeps (a map draws it about 230 points wide)
# A regional map's outlines (fine/<code>.cbor: a country's, its regions'), read only by a map
# whose scale shows more than TOLERANCE keeps (a region, a small country, an island: the
# Gulf of Morbihan, the Peloponnese's fingers), as COARSE_TOLERANCE's are by a world map's
FINE_TOLERANCE = 0.01  # degrees
FINE_DETAIL = 3 * DETAIL
TILE = 4  # degrees: a large area's name has a place in each tile this wide


def ints(points) -> list:
    return [[round(x * SCALE), round(y * SCALE)] for x, y in points]


def on_grid(polygon) -> list:
    """A polygon's outer rings on the atlas's grid (its hundredth of a degree), kept valid: each
    point rounded alone made a small land's sides cross (Bermuda, Kiribati, Norway's fjords at
    1:10m), a name's or a corner's test on its land then wrong there."""
    snapped = shapely.set_precision(shapely.make_valid(polygon), 1 / SCALE)
    return [list(g.exterior.coords)[:-1] for g in parts(snapped) if g.geom_type == "Polygon" and g.area > 0]


def parts(geometry) -> list:
    """A shapely geometry's single parts (its polygons, its lines), at any depth: a collection's
    multipolygon's too (make_valid's, of a small outline its points' rounding made cross itself)."""
    if geometry.is_empty:
        return []
    if not hasattr(geometry, "geoms"):
        return [geometry]
    return [part for g in geometry.geoms for part in parts(g)]


def polygonal(geometry):
    """A geometry's polygons, as one multipolygon: the lines and points a difference or an
    intersection leaves (where two shapes only touch) left out."""
    return shapely.MultiPolygon([g for g in parts(geometry) if g.geom_type == "Polygon"])


def ring_shapes(rings: list) -> list:
    """Rings on the atlas's grid (hundredths of a degree) as shapes in degrees, each made valid
    (a ring of fewer than three points none)."""
    return [shapely.make_valid(shapely.Polygon([(x / SCALE, y / SCALE) for x, y in r])) for r in rings if len(r) >= 3]


def land_of(rings: list):
    """Rings on the atlas's grid as one land in degrees (`ring_shapes`, joined)."""
    return shapely.union_all(ring_shapes(rings))


def simplified_together(shapes: list, tolerance: float, grid: float = 1 / SCALE) -> list:
    """Shapes that tile the land (countries, a country's regions, a year's states) simplified
    together, a border two share one line (shapely's coverage simplification: each simplified
    alone, two neighbours drew theirs apart), then put on the atlas's grid together (`grid`, a
    hundredth of a degree), kept valid: rounding each point alone made rings cross themselves
    (Norway's fjords), and two neighbours' common points stay common. Each shape's polygons
    only (`polygonal`)."""
    simple = shapely.coverage_simplify([polygonal(g) for g in shapes], tolerance)
    return list(shapely.set_precision(simple, grid))


def finer_enclaves(originals: list, simplified: list, grid: float = 1 / SCALE) -> list:
    """`simplified_together`'s shapes (`simplified`, of `originals`), each part lying wholly in
    another shape's outer ring (an enclave: Lesotho, San Marino, West Berlin, the small states of
    1815; SMALLEST at least) simplified alone, to the grid itself: its border is only the hole of the shape around
    it, which the atlas never draws (a country's outer rings alone), so no two borders drawn are
    pulled apart. Simplified with the others, West Berlin was a trapezoid of six points, drawn so
    in a zoom inset (up to 1:2,000,000)."""
    filled = [
        (n, shapely.Polygon(p.exterior)) for n, g in enumerate(originals) for p in parts(g) if p.geom_type == "Polygon"
    ]
    tree = shapely.STRtree([f for _, f in filled])
    grown: dict[int, object] = {}  # (each filled ring grown once, when a part is tried against it)

    def around(j: int):
        if j not in grown:
            grown[j] = filled[j][1].buffer(1e-7)
        return grown[j]

    out = []
    for n, (original, simple) in enumerate(zip(originals, simplified, strict=True)):
        enclaves = [
            p
            for p in parts(original)
            if p.geom_type == "Polygon" and any(filled[j][0] != n and around(j).covers(p) for j in tree.query(p))
        ]
        if not enclaves:
            out.append(simple)
            continue
        coarse, replaced = [q for q in parts(simple) if q.geom_type == "Polygon"], False
        for p in enclaves:
            # (one smaller than SMALLEST, Baarle-Hertog's bits a few hectares each, as it was: its
            # points on the grid moved it off its place, kept by #78's rule)
            if p.area < SMALLEST:
                continue
            fine = shapely.set_precision(shapely.Polygon(p.exterior).simplify(grid), grid)
            # (its coarse part replaced: the one that is mostly of it, never a part of the same
            # state beside it, a small German state's other bits in 1815)
            coarse, replaced = [q for q in coarse if q.intersection(p).area < 0.5 * q.area] + [fine], True
        # (a shape none of whose enclaves was replaced: as simplified together, untouched)
        out.append(polygonal(shapely.make_valid(shapely.union_all(coarse))) if replaced else simple)
    return out


def tolerance(*geometries) -> float:
    """How much a drawing of these keeps: what its map can show, TOLERANCE at least (Russia's
    regions drawn coarser than France's: they are never seen at France's scale)."""
    x0, y0, x1, y1 = shapely.total_bounds(geometries)
    return max(TOLERANCE, min(max(x1 - x0, y1 - y0), 180) / DETAIL)


def fine_tolerance(*geometries) -> float:
    """tolerance's for a regional map: FINE_TOLERANCE at least, a place's extent over FINE_DETAIL."""
    x0, y0, x1, y1 = shapely.total_bounds(geometries)
    return max(FINE_TOLERANCE, min(max(x1 - x0, y1 - y0), 180) / FINE_DETAIL)


# A point this near the 180th meridian is on it: Natural Earth cuts its shapes at 179.999897°,
# some a little short of it (the Aleutians' halves at 179.992° and -179.987°)
MERIDIAN_GAP = TOLERANCE


def joined_across(geometry):
    """A shape Natural Earth cuts along the 180th meridian (the Bering Sea, the Aleutians), its
    halves at either edge of the world, as one shape on its larger half's side: the smaller half
    moved by 360°, the two joined along the meridian. Its halves apart, as wide as the world,
    were simplified as coarsely as an ocean (the Bering Sea's west a wedge of nine points), each
    its own way along the meridian, a seam between them. A shape off the meridian, or round the
    whole world (the Arctic Ocean), as it is."""
    polygons = [g for g in parts(geometry) if g.geom_type == "Polygon"]
    if not polygons or shapely.total_bounds(polygons)[2] - shapely.total_bounds(polygons)[0] <= 300:
        return geometry
    east = sum(g.area for g in polygons if g.centroid.x > 0)
    west = sum(g.area for g in polygons if g.centroid.x <= 0)
    shift = -360 if east < west else 360

    def onto_meridian(xy):  # (both halves' edges exactly on it: joined, no sliver between them)
        near = np.abs(np.abs(xy[:, 0]) - 180) < MERIDIAN_GAP
        xy[near, 0] = np.sign(xy[near, 0]) * 180
        return xy

    moved = []
    for g in polygons:
        g = shapely.make_valid(shapely.transform(g, onto_meridian))
        moved.append(shapely.affinity.translate(g, shift) if (g.centroid.x > 0) == (shift < 0) else g)
    x0, _, x1, _ = shapely.total_bounds(moved)
    if x1 - x0 > 300:  # (round the whole world: no side to join it on)
        return geometry
    return shapely.union_all(moved)


def area_of(geometry, simplify: float | None = None, fine: bool = False) -> dict:
    """A drawn area: its outer rings (simplified, unless it already is: `simplify` its
    tolerance; its parts too small to see left out but its largest), the places a name goes
    (each part's point farthest inside it, the largest first). A shape across the 180th
    meridian joined on one side of it first (`joined_across`)."""
    geometry = joined_across(geometry)
    # (`fine`: a regional map's, fine_tolerance's, as fine/<kind>.cbor keeps it)
    detail = simplify or (fine_tolerance if fine else tolerance)(geometry)
    polygons = sorted(parts(geometry.simplify(detail) if simplify is None else geometry), key=lambda g: -g.area)
    polygons = [g for g in polygons if g.geom_type == "Polygon"]
    if not polygons:
        return {}
    kept = [g for g in polygons if g.area >= (3 * detail) ** 2] or polygons[:1]
    rings = one_side([ring for g in kept for ring in on_grid(g)])
    rings = [ints(r) for r in rings if len(r) >= 3]
    if not rings:  # (smaller than the grid: nothing to draw)
        return {}
    # Where its name goes: each part's point farthest inside; a large one's, in each tile too
    # (an ocean named wherever a map shows it)
    pieces = list(kept[:8])
    x0, y0, x1, y1 = geometry.bounds
    tile = TILE
    if max(x1 - x0, y1 - y0) > 2 * TILE:
        for i in range(math.ceil((x1 - x0) / tile)):
            for j in range(math.ceil((y1 - y0) / tile)):
                square = shapely.box(x0 + i * tile, y0 + j * tile, x0 + (i + 1) * tile, y0 + (j + 1) * tile)
                piece = max(parts(kept[0].intersection(square)), key=lambda g: g.area, default=None)
                if piece is not None and piece.geom_type == "Polygon" and piece.area >= tile * tile / 8:
                    pieces.append(piece)
    frame = box(rings)
    places = []
    for g in pieces:
        point = polylabel(g, tolerance=0.05)
        places.append([round(on_side(point.x, frame) * SCALE), round(point.y * SCALE)])
    return {"b": frame, "r": rings, "at": places}


def coarsen(countries: dict) -> dict[str, list]:
    """Each country's outline at a wide frame's scale (a continent or the world, where the
    map's lib draws it; in a file of their own, coarse.cbor or borders/<year>-coarse.cbor,
    read only by such a map), as cartography generalises by scale (Natural Earth's 1:110m beside its
    1:50m, a web map's tiles by zoom): the countries simplified together, a border two share
    simplified once (shapely's coverage simplification: neighbours stay joined), the islands
    too small to see at that scale left out but a country's largest. A far part ("t") keeps
    its own outline only: it overlaps its holder's, and an inset magnifies it."""
    codes = [code for code, c in countries.items() if "t" not in c and c.get("r")]
    shapes = []
    for code in codes:
        made = shapely.make_valid(
            shapely.MultiPolygon([shapely.Polygon(r) for r in countries[code]["r"] if len(r) >= 3])
        )
        shapes.append(
            shapely.union_all([g for g in shapely.get_parts(made) if g.geom_type in ("Polygon", "MultiPolygon")])
        )
    simple = simplified_together(shapes, COARSE_TOLERANCE * SCALE, grid=1)  # (in the grid's units)
    speck = COARSE_SPECK * SCALE * SCALE
    coarse = {}
    for code, g in zip(codes, simple, strict=True):
        parts = sorted(
            (p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and not p.is_empty), key=lambda p: -p.area
        )
        rings = []
        for i, part in enumerate(parts):
            if i > 0 and part.area < speck:
                continue
            ring = [[round(x), round(y)] for x, y in part.exterior.coords[:-1]]
            ring = [q for j, q in enumerate(ring) if j == 0 or q != ring[j - 1]]
            if len(ring) >= 3 and area(ring) != 0:
                rings.append(ring)
        if rings and sum(len(r) for r in rings) < sum(len(r) for r in countries[code]["r"]):
            coarse[code] = rings
    return coarse
