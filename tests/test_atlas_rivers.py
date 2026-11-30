"""tools/atlas.py's rivers and lakes on made-up features (no sources needed): a river's Lake
Centerline kept where no lake is drawn, cut where one is; a 1:10m lake drawn when large and
not already among the 1:50m ones."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas


def _line(kind: str, *points) -> dict:
    return {
        "properties": {"name": "Riviera", "featurecla": kind},
        "geometry": {"type": "LineString", "coordinates": points},
    }


def _lake(x0, y0, x1, y1, name="") -> dict:
    ring = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
    return {"properties": {"name": name}, "geometry": {"type": "Polygon", "coordinates": [ring]}}


def test_a_lake_centerline_is_kept_where_no_lake_is_drawn():
    """A river through two reservoirs, one drawn (x 2 to 3), one not (x 5 to 6): its line runs
    on through the one not drawn, stops at the shores of the drawn one; it had holes at both."""
    features = [
        _line("River", (0, 0), (2, 0)),
        _line("Lake Centerline", (2, 0), (3, 0)),
        _line("River", (3, 0), (5, 0)),
        _line("Lake Centerline", (5, 0), (6, 0)),
        _line("River", (6, 0), (8, 0)),
    ]
    drawn = {"features": [_lake(2, -0.5, 3, 0.5)]}
    (river,) = atlas.rivers({"features": features}, {"features": []}, drawn)
    xs = sorted(x / atlas.SCALE for line in river["l"] for x, _ in line)
    assert xs[0] == 0 and xs[-1] == 8
    assert not any(2.05 < x < 2.95 for x in xs)  # (never over the drawn lake)
    assert len(river["l"]) == 2  # (one line each side of it: none cut at 5 or 6)
    (before,) = atlas.rivers({"features": features}, {"features": []}, {"features": []})
    assert len(before["l"]) == 1  # (no lake drawn: one line, the centerlines kept whole)


def test_a_large_lake_of_the_finer_scale_drawn_once():
    """A 1:10m lake of LAKE_LEAST km² or more drawn beside the 1:50m ones, unless it is one of
    them; a smaller one not."""
    coarse = {"features": [_lake(10, 10, 11, 11, "Known")]}
    fine = {
        "features": [_lake(10, 10, 11, 11, "Known"), _lake(20, 10, 21, 11, "Reservoir"), _lake(30, 10, 30.01, 10.01)]
    }
    drawn = atlas.drawn_lakes(coarse, fine)
    assert [f["properties"]["name"] for f in drawn["features"]] == ["Known", "Reservoir"]
