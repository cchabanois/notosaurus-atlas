"""tools/atlas.py's outlines of made-up shapes across the 180th meridian (no sources needed): a
sea, a relief Natural Earth cuts there drawn as one shape, as finely as the same shape anywhere
else."""

import math
import sys
from pathlib import Path

import shapely
import shapely.affinity

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_shapes


def _sea(west: float, east: float):
    """A sea from 50° to 60° north, its north coast a wave of a degree every degree: from
    `west` to `east` degrees of longitude, unwrapped (past 180° when it crosses the meridian)."""
    steps = round((east - west) * 4)
    coast = [(west + i / 4, 60 + 0.5 * math.sin(i * math.pi / 2)) for i in range(steps + 1)]
    return shapely.Polygon([(west, 50), *coast, (east, 50)])


def _cut(sea, west_edge: float = 179.999897, east_edge: float = -180.0):
    """The sea as Natural Earth gives a shape across the meridian: its two halves at either edge
    of the world, the west one ending at `west_edge`, the east one starting at `east_edge`."""
    halves = [sea.intersection(shapely.box(0, -90, 180, 90)), sea.intersection(shapely.box(180, -90, 360, 90))]
    west = shapely.transform(halves[0], lambda xy: _squeezed(xy, 180, west_edge))
    east = shapely.transform(shapely.affinity.translate(halves[1], -360), lambda xy: _squeezed(xy, -180, east_edge))
    return shapely.MultiPolygon([west, east])


def _squeezed(xy, edge: float, to: float):
    xy[xy[:, 0] == edge, 0] = to
    return xy


def _drawn(drawn: dict):
    return shapely.Polygon([(x / atlas_shapes.SCALE, y / atlas_shapes.SCALE) for x, y in drawn["r"][0]])


def test_a_shape_across_the_180th_meridian_drawn_as_one():
    """A sea cut along the 180th meridian (the Bering Sea, the Aleutians), either half the
    larger, cut on the meridian or a little short of it: drawn as one ring on its larger half's
    side, as finely as the same sea away from the meridian. Each half was simplified as if the
    sea were as wide as the world (the Bering Sea's west a wedge of nine points), apart, a seam
    between them."""
    for west, east in ((170, 185), (175, 190)):
        sea = _sea(west, east)
        away = atlas_shapes.area_of(shapely.affinity.translate(sea, -60))  # (the same sea, off the meridian)
        for edges in ((179.999897, -180.0), (179.992, -179.987)):
            drawn = atlas_shapes.area_of(_cut(sea, *edges))
            assert len(drawn["r"]) == 1, (west, east, edges, len(drawn["r"]))
            ring = _drawn(drawn)
            assert ring.is_valid
            assert math.isclose(ring.area, sea.area, rel_tol=0.01), (ring.area, sea.area)
            assert len(drawn["r"][0]) >= 0.9 * len(away["r"][0]), (len(drawn["r"][0]), len(away["r"][0]))
            # (on its larger half's side, in one piece)
            (x0, _, x1, _) = drawn["b"]
            assert x1 - x0 == (east - west) * atlas_shapes.SCALE
            assert (x1 > 180 * atlas_shapes.SCALE) if 180 - west > east - 180 else (x0 < -180 * atlas_shapes.SCALE)


def test_a_shape_round_the_world_left_as_it_is():
    """A shape round the whole world (the Arctic Ocean, the Southern Ocean): nothing to join it
    on, drawn as before, from one edge of the world to the other."""
    ocean = shapely.Polygon([(-180, 60), (180, 60), (180, 70), (90, 72), (-180, 70)])
    drawn = atlas_shapes.area_of(ocean)
    assert drawn["b"][0] == -180 * atlas_shapes.SCALE and drawn["b"][2] == 180 * atlas_shapes.SCALE
