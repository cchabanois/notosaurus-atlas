"""tools/atlas.py's name places on made-up shapes (no sources needed): a shape across the 180th
meridian named in its frame, on whichever side its larger part lies."""

import sys
from pathlib import Path

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_shapes


def _across(west: float, east: float):
    """A sea from 50° to 60° north across the 180th meridian, cut there as Natural Earth cuts it:
    `west` degrees of it west of the meridian (from -180), `east` degrees east of it (to 180)."""
    return shapely.MultiPolygon([shapely.box(-180, 50, -180 + west, 60), shapely.box(180 - east, 50, 180, 60)])


def _names_in_frame(drawn: dict) -> bool:
    (x0, _, x1, _) = drawn["b"]
    return all(x0 <= x <= x1 for x, _ in drawn["at"])


def test_a_shape_across_the_180th_meridian_named_on_its_larger_parts_side():
    """A sea across the 180th meridian (the Bering Sea, the Aleutians): drawn in one piece on its
    larger part's side, each of its names placed in that frame, within the sea. Its larger part
    west of the meridian, its smaller part's name was left 360° away, on the other edge of the
    world."""
    for west, east in ((15, 5), (5, 15)):
        drawn = atlas_shapes.area_of(_across(west, east), simplify=0.01)
        (x0, _, x1, _) = drawn["b"]
        assert x1 - x0 == 20 * atlas_shapes.SCALE  # (in one piece)
        assert _names_in_frame(drawn), (west, east, drawn["b"], drawn["at"])
        # (on its larger part's side, its smaller part moved by 360°)
        assert (x0 == (-180 - east) * atlas_shapes.SCALE) if west > east else (x1 == (180 + west) * atlas_shapes.SCALE)
        assert all(50 * atlas_shapes.SCALE < y < 60 * atlas_shapes.SCALE for _, y in drawn["at"])


def test_a_shape_off_the_180th_meridian_named_where_it_is():
    """A shape short of the 180th meridian, on either side of it: its names where its parts are,
    none moved."""
    for x in (-180, 172):
        sea = shapely.MultiPolygon([shapely.box(x, 50, x + 4, 54), shapely.box(x + 6, 50, x + 8, 54)])
        drawn = atlas_shapes.area_of(sea, simplify=0.01)
        assert drawn["b"][0] == x * atlas_shapes.SCALE and drawn["b"][2] == (x + 8) * atlas_shapes.SCALE
        assert [round(a / atlas_shapes.SCALE) for a, _ in drawn["at"]] == [x + 2, x + 7]
