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
    z, step = grid(dem, cell, land.bounds[2])
    z = doubled(smoothed(z, sigma))
    step /= 2
    ice = ice_shape(glaciers, shelves, land, tolerance, least)
    layers = []
    below = land
    for threshold in THRESHOLDS:
        simple = [rounded(p).simplify(tolerance) for p in traced(z, step, threshold) if p.area >= least / 4]
        area = shapely.union_all([shapely.make_valid(p) for p in simple if not p.is_empty])
        area = shapely.intersection(area, below)
        area = shapely.MultiPolygon(kept(area, least))
        below = area
        layers.append(shapely.difference(area, ice))
    return {
        "t": list(THRESHOLDS),
        "l": [stored(shapely.MultiPolygon(kept(a, least)), size) for a in layers],
        "i": stored(ice, size),
    }
