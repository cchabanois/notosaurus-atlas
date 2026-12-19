"""The land's elevation in tints (hypsometric tints: tools/atlas.py's elevation/<level>.cbor, a
map's `elevation: true`): NOAA's ETOPO 2022 relief model (its 60 arc-second grid of the
surface, the ice sheets' top; CC0 1.0, its citation asked: DOI 10.25921/fd45-gt74) in classes
of altitude, as a school atlas draws them, and Natural Earth's glaciated areas and Antarctic ice
shelves, the ice, white.

Each level is drawn by maps of a scale (draw.typ picks it by the frame, the same API): the
grid read averaged to the level's cell, smoothed (a gaussian a cell or so wide: the classes'
edges follow the terrain, not the grid's steps), doubled (bilinear: an edge between two cells
half a cell from either), each class's area (the land at THRESHOLDS[i] or higher) traced on it,
its corners cut (Chaikin's: no cell's step left) then simplified by the level's tolerance, its
specks and pinholes left out (`least`), each class within the one below (nested: drawn over
it, never past it), the ice taken out of them (drawn white over them), and all of them clipped
to the atlas's own land of that scale (the coasts the countries' own points: a tint never past
the coast drawn). The lowest class is no data: the land itself, which draw.typ fills in its
colour.

Each polygon its box ("b") and rings ("r", the outer one first, its holes after), stored by
delta as every outline of the atlas; a level cut in cells of its `tiles` degrees (a map reads the
polygons near its frame only, a large class's area not read whole for a small map), a coarse
one not cut (a world map reads it all). A level's file: {"t": THRESHOLDS, "l": the classes'
polygons, one list a class from the second up, "i": the ice's}."""

import hashlib
import io
import itertools
import math

import numpy as np
import shapely
from atlas_shapes import SCALE, parts
from shapely.geometry import shape

# The relief model: NOAA's ETOPO 2022, its 60″ grid of the surface (ice sheets' top), pinned by
# its URL and its sha256 (a file unlike it refused, never drawn); some 470 MB, read once
ETOPO_URL = (
    "https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/60s/60s_surface_elev_gtif/"
    "ETOPO_2022_v1_60s_N90W180_surface.tif"
)
ETOPO = "ETOPO_2022_v1_60s_N90W180_surface.tif"
ETOPO_SHA256 = "9d27d4b8ea8e76977e2988bca667d7c8fa68b927355feffcddd6b4875a7fd08e"
# The ice: Natural Earth's glaciated areas (the ice sheets, the glaciers) and Antarctica's ice
# shelves (its land in the atlas, as Natural Earth's countries draw it)
GLACIERS = "ne_10m_glaciated_areas.geojson"
ICE_SHELVES = "ne_10m_antarctic_ice_shelves_polys.geojson"

# The classes' lower bounds in metres, as school atlases draw them: lowlands under 200 m, hills,
# low and middle mountains, high mountains from 2,000 m; and 3,000 m, the high plateaus and
# ranges a world map tells from the rest (Tibet, the Altiplano, the Pamir, Ethiopia's highlands
# from Iran's plateau or the Rockies' foothills)
THRESHOLDS = (200, 500, 1000, 2000, 3000)

# Each level: (cell: the grid read averaged to it, in arc minutes; sigma: the smoothing's, in
# cells; tolerance: the simplification's, in degrees; least: a speck or a pinhole smaller than
# this left out, in square degrees; tiles: the cells its file is cut in, in degrees, 0 none)
LEVELS = {
    # a world map, a pole's (the countries' coarse outlines: 0.15°)
    "coarse": (6, 1.0, 0.3, 0.5, 0),
    # a continent (from MEDIUM_FROM in draw.typ: a degree some 7 pt long or less)
    "medium": (3, 1.0, 0.1, 0.08, 10),
    # a country (the countries' outlines: 0.03°)
    "normal": (2, 0.75, 0.025, 0.01, 10),
}

# The lowlands' lines drawn looser than the mountains': a level's classes by their lower bound,
# each its (sigma, tolerance, least) instead of the level's (LEVELS', FINE's), the others the
# level's own. On a country's or a region's map the 200 m line's wiggle round every small valley,
# a hill's speck and a valley's pinhole tell nothing (the plains from the hills is what the line
# says), and the 200 m and 500 m lines are most of a level's points (some two thirds of the fine
# level's: the land is longest where it is lowest); the mountains' lines stay as they were (the
# Alps' valleys, a massif's heights). Each class still within the one below whatever their
# tolerances (cut to it: elevation_level's, fine_tile's). The fine level's 200 m line smoothed
# twice as wide (a gaussian a cell wide: its steps round each hillock gone), simplified some
# three times as much (0.04°, a regional map's millimetre or so) and its specks under some 50 km²
# left out; the 500 m line half way, its specks under some 25 km²: the level some 3.5 MB, not 5
# (the package under Typst Universe's 15 MiB, its files counted unpacked). The normal level's
# simplified twice as much, its specks as ever (larger ones left out took a plateau cut by
# fjords, Iceland's Westfjords): some 870 KB, not 970
LOWLANDS: dict[str, dict[int, tuple[float, float, float]]] = {
    "normal": {200: (0.75, 0.05, 0.01), 500: (0.75, 0.04, 0.01)},
    "fine": {200: (1.0, 0.04, 0.004), 500: (0.75, 0.025, 0.002)},
}


def by_class(level: str, sigma: float, tolerance: float, least: float) -> list[tuple[float, float, float]]:
    """Each class's (sigma, tolerance, least) at a level, THRESHOLDS' order: LOWLANDS' for the
    lowlands', the level's own else."""
    given = LOWLANDS.get(level, {})
    return [given.get(threshold, (sigma, tolerance, least)) for threshold in THRESHOLDS]


def checked_etopo(raw: bytes) -> bytes:
    """The relief model as downloaded: refused unless it is the one pinned (ETOPO_SHA256)."""
    found = hashlib.sha256(raw).hexdigest()
    if found != ETOPO_SHA256:
        raise ValueError(f"{ETOPO}: sha256 {found}, not the {ETOPO_SHA256} pinned (tools/atlas_elevation.py)")
    return raw


def _open(dem):
    """The relief model opened (rasterio), from its path or its bytes."""
    import rasterio
    from rasterio.io import MemoryFile

    if isinstance(dem, bytes | bytearray):
        return MemoryFile(io.BytesIO(dem)).open()
    return rasterio.open(dem)


def grid(dem, cell: int, east: float) -> tuple[np.ndarray, float]:
    """The model averaged to cells of `cell` arc minutes, west to east from -180° and on to
    `east` (the atlas keeps a land across the 180th meridian on one side: Chukotka's east beyond
    180°), north to south; the sea (and what the model leaves empty) below 0. Its cell in degrees."""
    from rasterio.enums import Resampling

    with _open(dem) as d:
        assert d.width == 360 * 60 and d.height == 180 * 60, (d.width, d.height)
        z = d.read(1, out_shape=(180 * 60 // cell, 360 * 60 // cell), resampling=Resampling.average)
        empty = d.nodata
    z = np.where(z == empty, -1, z).astype(np.float32)
    beyond = math.ceil((east - 180) * 60 / cell)
    if beyond > 0:
        z = np.concatenate([z, z[:, :beyond]], axis=1)
    return z, cell / 60


def smoothed(z: np.ndarray, sigma: float) -> np.ndarray:
    """A gaussian blur `sigma` cells wide (each axis apart, the edges' cells repeated beyond)."""
    radius = max(1, math.ceil(3 * sigma))
    weights = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    weights /= weights.sum()
    for axis in (0, 1):
        padded = np.pad(z, [(radius, radius) if a == axis else (0, 0) for a in (0, 1)], mode="edge")
        out = np.zeros_like(z)
        n = z.shape[axis]
        for i, w in enumerate(weights):
            out += w * (padded[i : i + n] if axis == 0 else padded[:, i : i + n])
        z = out
    return z


def doubled(z: np.ndarray) -> np.ndarray:
    """A grid twice as fine (bilinear): its cells' values, and between each two their mean."""
    h, w = z.shape
    out = np.empty((2 * h - 1, 2 * w - 1), dtype=z.dtype)
    out[::2, ::2] = z
    out[1::2, ::2] = (z[:-1] + z[1:]) / 2
    out[:, 1::2] = (out[:, :-2:2] + out[:, 2::2]) / 2
    return out


def traced(z: np.ndarray, step: float, threshold: float) -> list:
    """The polygons where `z` (`doubled`'s: its values `step` degrees apart, the first one at
    the first cell's middle, a step east and south of -180°, 90°) is `threshold` or more, each
    value the middle of a cell of its own."""
    import rasterio.features
    from rasterio.transform import Affine

    mask = (z >= threshold).astype(np.uint8)
    transform = Affine(step, 0, -180 + step / 2, 0, -step, 90 - step / 2)
    found = rasterio.features.shapes(mask, mask=mask.astype(bool), transform=transform, connectivity=4)
    return [shape(g) for g, _ in found]


def rounded(p, times: int = 2):
    """A traced polygon's corners cut (Chaikin's: each side's quarters kept, `times` over): the
    grid's steps, a cell's square corners, become the slopes' curves; then simplified."""

    def cut(ring) -> np.ndarray:
        points = np.asarray(ring.coords)[:-1]
        for _ in range(times):
            after = np.roll(points, -1, axis=0)
            points = np.stack([0.75 * points + 0.25 * after, 0.25 * points + 0.75 * after], axis=1).reshape(-1, 2)
        return points

    return shapely.make_valid(shapely.Polygon(cut(p.exterior), [cut(h) for h in p.interiors]))


def polygons(geometry) -> list:
    return [p for p in parts(geometry) if p.geom_type == "Polygon" and not p.is_empty]


def kept(geometry, least: float) -> list:
    """A geometry's polygons of `least` square degrees or more, their holes smaller filled."""
    out = []
    for p in polygons(geometry):
        if p.area < least:
            continue
        holes = [h for h in p.interiors if shapely.Polygon(h).area >= least]
        out.append(shapely.Polygon(p.exterior, holes) if len(holes) != len(p.interiors) else p)
    return out


def land_shape(rings: list):
    """The atlas's land (its countries' rings, on its grid) as one shape in degrees."""
    shapes = [shapely.make_valid(shapely.Polygon([(x / SCALE, y / SCALE) for x, y in r])) for r in rings if len(r) >= 3]
    return shapely.union_all(shapes)


def ice_shape(glaciers: dict, shelves: dict, land, tolerance: float, least: float):
    """The ice on the land: Natural Earth's glaciers and ice sheets, Antarctica's ice shelves,
    simplified by the level's tolerance, within the land (its coast the land's own)."""
    shapes = [shapely.make_valid(shape(f["geometry"])) for data in (glaciers, shelves) for f in data["features"]]
    ice = shapely.union_all(shapes).simplify(tolerance)
    ice = shapely.intersection(shapely.make_valid(ice), land)
    return shapely.MultiPolygon(kept(ice, least))


def tiles(geometry, size: float) -> dict[tuple[int, int], list]:
    """A geometry cut in cells of `size` degrees: each cell's polygons, by its south-west corner
    (in cells)."""
    out: dict[tuple[int, int], list] = {}
    x0, y0, x1, y1 = geometry.bounds
    for i in range(math.floor(x0 / size), math.floor(x1 / size) + 1):
        for j in range(math.floor(y0 / size), math.floor(y1 / size) + 1):
            box = shapely.box(i * size, j * size, (i + 1) * size, (j + 1) * size)
            found = polygons(shapely.intersection(geometry, box))
            if found:
                out[(i, j)] = found
    return out


def on_grid(geometry):
    """A shape on the atlas's grid (hundredths of a degree), kept valid."""
    return shapely.set_precision(shapely.make_valid(geometry), 1 / SCALE)


def encoded(p) -> dict | None:
    """A polygon as a level's file stores it: its box, its rings by delta (its outer one first),
    on the atlas's grid; none when nothing is left of it there."""
    rings = []
    for ring in [p.exterior, *p.interiors]:
        points = [(round(x * SCALE), round(y * SCALE)) for x, y in ring.coords[:-1]]
        points = [q for i, q in enumerate(points) if i == 0 or q != points[i - 1]]
        if len(points) >= 3:
            flat: list[int] = []
            x0 = y0 = 0
            for x, y in points:
                flat += [x - x0, y - y0]
                x0, y0 = x, y
            rings.append(flat)
        elif not rings:
            return None
    x0, y0, x1, y1 = p.bounds
    box = [round(x0 * SCALE), round(y0 * SCALE), round(x1 * SCALE), round(y1 * SCALE)]
    return {"b": box, "r": rings}


def stored(geometry, size: float) -> list:
    """A class's or the ice's polygons as stored: cut in cells of `size` degrees (none: whole),
    each encoded, in a fixed order (by cell, then by box)."""
    if size == 0:
        found = polygons(on_grid(geometry))
    else:
        found = [p for _, ps in sorted(tiles(geometry, size).items()) for q in ps for p in polygons(on_grid(q))]
    out = [e for e in map(encoded, found) if e is not None]
    return sorted(out, key=lambda e: (e["b"], len(e["r"]), e["r"][0][:4]))


def elevation_level(dem, land_rings: list, glaciers: dict, shelves: dict, level: str) -> dict:
    """A level's file (elevation/<level>.cbor): the classes from the second up, each its
    polygons, within the one below, the ice taken out; the ice; all within `land_rings` (the
    countries' rings a map of that level draws)."""
    cell, sigma, tolerance, least, size = LEVELS[level]
    land = land_shape(land_rings)
    shapely.prepare(land)
    model, step = grid(dem, cell, land.bounds[2])
    step /= 2
    ice = ice_shape(glaciers, shelves, land, tolerance, least)
    layers = []
    below = land
    # (the grid smoothed by each class's sigma, made again when it changes: one at a time, the
    # last let go first, a gigabyte or so each)
    z, smoothed_by = None, None
    for threshold, (own_sigma, own_tolerance, own_least) in zip(
        THRESHOLDS, by_class(level, sigma, tolerance, least), strict=True
    ):
        if own_sigma != smoothed_by:
            z = None
            z, smoothed_by = doubled(smoothed(model, own_sigma)), own_sigma
        simple = [rounded(p).simplify(own_tolerance) for p in traced(z, step, threshold) if p.area >= own_least / 4]
        area = shapely.union_all([shapely.make_valid(p) for p in simple if not p.is_empty])
        area = shapely.intersection(area, below)
        area = shapely.MultiPolygon(kept(area, own_least))
        below = area
        layers.append(shapely.MultiPolygon(kept(shapely.difference(area, ice), own_least)))
    return {
        "t": list(THRESHOLDS),
        "l": [stored(a, size) for a in layers],
        "i": stored(ice, size),
    }


# The fine level, a regional map's (draw.typ: a map drawing the countries' fine outlines, their
# 0.01°): the model's own grid (cells of 1′, some 1.8 km; the sea at 0 m), smoothed lightly (a
# gaussian half a cell wide: 0.75 filled the Alps' valleys, Saint-Moritz's 1,800 m drawn over 2,000), tripled
# (bilinear: an edge between two cells where the slope crosses it, not on the cells' steps),
# each class traced, its corners cut, simplified by about the fine outlines' tolerance and its
# corners cut again (no angle of the simplification's seen on a regional map), and clipped to
# the land a regional map draws (each country's fine outline, its own else). Made tile by tile,
# tiles of FINE's last degrees (a regional map reads its few, elevation/fine/<tile>.cbor), each
# from the model read FINE_MARGIN around it: as LEVELS' (cell, sigma, tolerance, least, tiles).
# These its classes' from 1,000 m up (a speck under some 18 km² left out: a small island's
# heights kept, Tahiti's over 1,000 m, New Caledonia's Mont Panié), the lowlands' looser
# (LOWLANDS): some 1.8 MB gzipped, 3.5 MB unpacked (all of them so, 2.3 and 4.9; sigma 0.75 and
# a tolerance of 0.01°, 2.2 MB gzipped)
FINE = (1, 0.5, 0.012, 0.0015, 5)
FINE_TIMES = 3
FINE_MARGIN = 0.25  # degrees: past the smoothing's reach (3 sigmas, 0.05° at most), a speck's or a hole's size
FINE_SIDE = 0.05  # degrees: a traced side longer than this cut (cut_long)
# (a class's speck judged by its area as traced, against `least`: its corners cut and simplified,
# a small one is some 40 % smaller, and judged then a small island's heights were left out,
# Tahiti's over 1,000 m, Mount Pelée's over 500. What is left of it once cut to the land and the
# class below left out under `least` / FINE_CUT: a sliver the cut made)
FINE_CUT = 2
# (the tiles made a band of FINE_BAND tiles, west to east, at a time: a step of the build's each,
# made side by side, kept on its own)
FINE_BAND = 6


def window(model, west: float, south: float, east: float, north: float) -> np.ndarray:
    """The model's own grid (`model`: opened, _open's) from `west` to `east` and `south` to
    `north` (degrees, on its cells' edges), north to south: past the 180th meridian its other
    side's (wrapped round), past a pole its last row repeated; the sea (and what the model
    leaves empty) below 0."""
    from rasterio.windows import Window

    per = model.width // 360
    c0, c1 = round((west + 180) * per), round((east + 180) * per)
    r0, r1 = round((90 - north) * per), round((90 - south) * per)
    top, bottom = max(r0, 0), min(r1, model.height)
    pieces = []
    c = c0
    while c < c1:
        start = c % model.width
        n = min(c1 - c, model.width - start)
        pieces.append(model.read(1, window=Window(start, top, n, bottom - top)))
        c += n
    z = np.concatenate(pieces, axis=1)
    z = np.where(z == model.nodata, -1, z).astype(np.float32)
    return np.pad(z, ((top - r0, r1 - bottom), (0, 0)), mode="edge")


def upsampled(z: np.ndarray, times: int) -> np.ndarray:
    """A grid `times` as fine (bilinear): its cells' values, and between each two `times - 1`
    more, evenly (each value the same whatever the window: its two neighbours' own)."""

    def along(a: np.ndarray, axis: int) -> np.ndarray:
        n = a.shape[axis]
        at = np.arange((n - 1) * times + 1)
        i = np.minimum(at // times, n - 2)
        f = ((at - i * times) / times).astype(np.float32)
        shape = [1, 1]
        shape[axis] = -1
        f = f.reshape(shape)
        return np.take(a, i, axis=axis) * (1 - f) + np.take(a, i + 1, axis=axis) * f

    return along(along(z, 0), 1)


def chaikin(points: np.ndarray, times: int = 2) -> np.ndarray:
    """A closed ring's corners cut (rounded's: each side's quarters kept, `times` over)."""
    for _ in range(times):
        after = np.roll(points, -1, axis=0)
        points = np.stack([0.75 * points + 0.25 * after, 0.25 * points + 0.75 * after], axis=1).reshape(-1, 2)
    return points


def cut_long(points: np.ndarray, most: float) -> np.ndarray:
    """A traced ring (its sides along the grid's lines) with a point put at every multiple of
    `most` degrees its longer sides cross: chaikin's cut no wider than `most`'s quarter (a
    side along the window's edge, where the model was cut, its corners not cut far into the
    tile), and the same points whatever the window (where they lie, not where a side starts)."""
    after = np.roll(points, -1, axis=0)
    out: list = []
    for p, q in zip(points, after, strict=True):
        out.append(p)
        axis = 0 if p[0] != q[0] else 1
        lo, hi = sorted((p[axis], q[axis]))
        if hi - lo <= most:
            continue
        marks = np.arange(math.floor(lo / most) + 1, math.ceil(hi / most)) * most
        marks = marks[(marks > lo) & (marks < hi)]
        for v in marks if q[axis] > p[axis] else marks[::-1]:
            point = p.copy()
            point[axis] = v
            out.append(point)
    return np.asarray(out)


def softened(line: np.ndarray, times: int) -> np.ndarray:
    """An open line's corners cut (chaikin's), its ends kept."""
    for _ in range(times):
        if len(line) < 3:
            break
        a, b = line[:-1], line[1:]
        middle = np.stack([0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b], axis=1).reshape(-1, 2)
        line = np.vstack([line[:1], middle[1:-1], line[-1:]])
    return line


def anchored(points: np.ndarray, tolerance: float, size: float) -> np.ndarray:
    """A closed ring (its points, the first not repeated) simplified by `tolerance`, each of its
    pieces from one crossing of the tiles' edges (every `size` degrees) to the next apart, those
    crossings kept: a line from a tile into the next simplified the same in either, whatever
    else of the ring each reads (their seam without a step)."""
    after = np.roll(points, -1, axis=0)
    cell, cell_after = np.floor(points / size), np.floor(after / size)
    crossing = np.nonzero((cell != cell_after).any(axis=1))[0]
    if len(crossing) == 0:
        found = shapely.simplify(shapely.LinearRing(points), tolerance)
        if found.is_empty:
            return np.empty((0, 2))
        found = np.asarray(found.coords)[:-1]
        return chaikin(found, 1) if len(found) >= 3 else found
    # (each crossing put in, its segment cut there: on a tile's edge, an anchor)
    out: list = []
    anchors: list[int] = []
    start = 0
    for k in crossing:
        out.extend(points[start : k + 1])
        p, q = points[k], after[k]
        ts = []
        for axis in (0, 1):
            lo, hi = sorted((cell[k, axis], cell_after[k, axis]))
            for line in np.arange(lo + 1, hi + 1) * size:
                ts.append((line - p[axis]) / (q[axis] - p[axis]))
        for t in sorted(ts):
            point = p + t * (q - p)
            if len(out) and np.array_equal(out[-1], point):
                anchors.append(len(out) - 1)
                continue
            anchors.append(len(out))
            out.append(point)
        start = k + 1
    out.extend(points[start:])
    ring = np.asarray(out)
    # (from the first anchor round to it again, each piece between two simplified apart, its ends kept)
    first = anchors[0]
    ring = np.roll(ring, -first, axis=0)
    marks = [*sorted({(a - first) % len(ring) for a in anchors}), len(ring)]
    closed = np.vstack([ring, ring[:1]])
    kept: list = []
    for a, b in itertools.pairwise(marks):
        piece = closed[a : b + 1]
        line = shapely.simplify(shapely.LineString(piece), tolerance) if len(piece) > 2 else shapely.LineString(piece)
        kept.extend(softened(np.asarray(line.coords), 1)[:-1])
    return np.asarray(kept)


def fine_traced(z: np.ndarray, west: float, north: float, threshold: float) -> list[list[np.ndarray]]:
    """The polygons (each its rings, the outer one first) where `z` (a window's grid, tripled:
    its first value the middle of the model's first cell from `west`, `north`) is `threshold`
    or more, each value the middle of a cell of its own; their corners on the tripled cells'
    lattice, the same floats whatever the window."""
    import rasterio.features
    from rasterio.transform import Affine

    lattice = 60 * FINE_TIMES  # (a tripled cell's edges every 1/180°)
    step = 1 / lattice
    half = 1 / 120
    mask = (z >= threshold).astype(np.uint8)
    transform = Affine(step, 0, west + half - step / 2, 0, -step, north - half + step / 2)
    found = rasterio.features.shapes(mask, mask=mask.astype(bool), transform=transform, connectivity=4)
    return [[np.round(np.asarray(r)[:-1] * lattice) / lattice for r in g["coordinates"]] for g, _ in found]


def _within(geometry, least: float, inner, pinhole: float | None = None) -> list:
    """kept's, those of a window: a polygon reaching past `inner` (the window less its margin's
    edge, where the model was cut) kept whatever its size (a larger one there, read in part);
    its holes under `pinhole` filled (`least` when none)."""
    pinhole = least if pinhole is None else pinhole
    out = []
    for p in polygons(geometry):
        if p.area < least and inner.contains(p):
            continue
        holes = [h for h in p.interiors if shapely.Polygon(h).area >= pinhole]
        out.append(shapely.Polygon(p.exterior, holes) if len(holes) != len(p.interiors) else p)
    return out


def fine_ice(glaciers: dict, shelves: dict):
    """The fine level's ice: Natural Earth's glaciers and ice sheets, Antarctica's ice shelves,
    simplified by its tolerance (made once: each tile cut from it, within its land)."""
    shapes = [shapely.make_valid(shape(f["geometry"])) for data in (glaciers, shelves) for f in data["features"]]
    return shapely.make_valid(shapely.union_all(shapes).simplify(FINE[2]))


def fine_tile(model, x: int, y: int, land, ice) -> dict | None:
    """A tile of the fine level (south-west corner `x`, `y`, in tiles): its classes from the
    second up, each within the one below, the ice taken out; its ice; all within `land` (the
    land a regional map draws, near it); none when it holds neither."""
    _, sigma, tolerance, least, size = FINE
    box = shapely.box(x * size, y * size, (x + 1) * size, (y + 1) * size)
    west, south, east, north = (
        x * size - FINE_MARGIN,
        y * size - FINE_MARGIN,
        (x + 1) * size + FINE_MARGIN,
        (y + 1) * size + FINE_MARGIN,
    )
    frame = shapely.box(west, south, east, north)
    inner = frame.buffer(-2 / (60 * FINE_TIMES), join_style="mitre")
    land = shapely.MultiPolygon(polygons(shapely.intersection(land, frame)))
    if shapely.intersection(land, box).area == 0:
        return None
    # (the sea at 0 m, not its depth: an island's or a coast's heights not drowned by the
    # smoothing, the lowlands' wider; the grid smoothed by each class's sigma)
    read = np.maximum(window(model, west, south, east, north), 0)
    classes = by_class("fine", sigma, tolerance, least)
    grids = {s: upsampled(smoothed(read, s), FINE_TIMES) for s, _, _ in classes}
    ice = shapely.MultiPolygon(polygons(shapely.intersection(ice, land)) if not ice.is_empty else [])
    layers = []
    below = land
    for threshold, (own_sigma, own_tolerance, own_least) in zip(THRESHOLDS, classes, strict=True):
        found = []
        # (a speck judged by its area as traced, the cut's slivers after: FINE_CUT)
        for rings in fine_traced(grids[own_sigma], west, north, threshold):
            raw = shapely.Polygon(rings[0], rings[1:])
            if raw.area < own_least and inner.contains(raw):
                continue
            simple = [anchored(chaikin(cut_long(r, FINE_SIDE)), own_tolerance, size) for r in rings]
            if len(simple[0]) < 3:
                continue
            found.append(shapely.make_valid(shapely.Polygon(simple[0], [h for h in simple[1:] if len(h) >= 3])))
        area = shapely.intersection(shapely.union_all(found), below) if found else shapely.Polygon()
        area = shapely.MultiPolygon(_within(area, own_least / FINE_CUT, inner, own_least))
        below = area
        kept_here = _within(shapely.difference(area, ice), own_least / FINE_CUT, inner, own_least)
        layers.append(shapely.MultiPolygon(kept_here))
    # (on the atlas's grid before cut to the tile: an edge along the tile's, a hair from it, put
    # on it the same in either tile, never on one side alone)
    out = {
        "l": [stored(shapely.intersection(on_grid(a), box), 0) for a in layers],
        "i": stored(shapely.intersection(on_grid(ice), box), 0),
    }
    return out if any(out["l"]) or out["i"] else None


def fine_tile_name(x: int, y: int) -> str:
    """A fine tile's file name: its south-west corner, in degrees (e5n45: 5° E, 45° N)."""
    size = FINE[4]
    return f"{'w' if x < 0 else 'e'}{abs(x * size)}{'s' if y < 0 else 'n'}{abs(y * size)}"


def fine_band(dem, land_rings: list, ice, band: int) -> dict:
    """The fine level's tiles of a band (FINE_BAND tiles west to east, `band` counted from
    -180°, north to south whole): {tile's name: its box and its file's data}, those that hold
    something; `land_rings` the land a regional map draws, `ice` fine_ice's."""
    size = FINE[4]
    xs = range(-180 // size + band * FINE_BAND, -180 // size + (band + 1) * FINE_BAND)
    west, east = xs[0] * size - FINE_MARGIN, (xs[-1] + 1) * size + FINE_MARGIN
    shapes = []
    for r in land_rings:
        if len(r) >= 3 and max(p[0] for p in r) >= west * SCALE and min(p[0] for p in r) <= east * SCALE:
            shapes.append(shapely.make_valid(shapely.Polygon([(px / SCALE, py / SCALE) for px, py in r])))
    tree = shapely.STRtree(shapes)
    ice_parts = polygons(shapely.intersection(ice, shapely.box(west, -90, east, 90)))
    ice_tree = shapely.STRtree(ice_parts)
    out = {}
    with _open(dem) as model:
        for x in xs:
            for y in range(-90 // size, 90 // size):
                frame = shapely.box(
                    x * size - FINE_MARGIN,
                    y * size - FINE_MARGIN,
                    (x + 1) * size + FINE_MARGIN,
                    (y + 1) * size + FINE_MARGIN,
                )
                near = tree.query(frame, predicate="intersects")
                if len(near) == 0:
                    continue
                land = shapely.union_all([shapely.intersection(shapes[i], frame) for i in near])
                ice_near = ice_tree.query(frame, predicate="intersects")
                ice_here = shapely.union_all([shapely.intersection(ice_parts[i], frame) for i in ice_near])
                found = fine_tile(model, x, y, land, ice_here)
                if found is not None:
                    box = [x * size * SCALE, y * size * SCALE, (x + 1) * size * SCALE, (y + 1) * size * SCALE]
                    out[fine_tile_name(x, y)] = {"b": box} | found
    return out


def fine_bands() -> int:
    """How many bands the fine level is made in: the world west to east, and on past the 180th
    meridian (the land the atlas keeps beyond it: Chukotka's east)."""
    size = FINE[4]
    return math.ceil((360 // size + 2) / FINE_BAND)
