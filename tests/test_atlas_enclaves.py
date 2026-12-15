"""Enclaves (tools/atlas_shapes.py's finer_enclaves): a part lying wholly in another shape's outer
ring simplified alone, finer, after the shapes simplified together; the others as they were."""

import math
import sys
from pathlib import Path

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from atlas_shapes import TOLERANCE, finer_enclaves, simplified_together


def _jagged(cx: float, cy: float, r: float, n: int = 360) -> shapely.Polygon:
    """A ring of `n` points round (cx, cy), its radius wobbling by a quarter, 15 times: a
    border's bends."""
    return shapely.Polygon(
        [
            (cx + r * (1 + 0.25 * math.sin(15 * a)) * math.cos(a), cy + r * (1 + 0.25 * math.sin(15 * a)) * math.sin(a))
            for a in (2 * math.pi * k / n for k in range(n))
        ]
    )


def test_an_enclave_kept_finer_its_neighbours_as_they_were():
    """A land 0.3° across (West Berlin's size) in another, a third beside them: simplified
    together at TOLERANCE, the enclave a few points; finer_enclaves keeps its bends (its border
    only the other's hole, never drawn), the two others as simplified together."""
    enclave = _jagged(10, 10, 0.15)
    around = shapely.box(8, 8, 12, 12).difference(enclave)
    beside = shapely.box(12, 8, 14, 12)
    shapes = [around, enclave, beside]
    together = simplified_together(shapes, TOLERANCE)
    finer = finer_enclaves(shapes, together)

    # (its bends kept: no farther from them than about the grid's hundredth of a degree, where
    # simplified together it strayed by nearly TOLERANCE)
    assert together[1].hausdorff_distance(enclave) > 0.02
    assert finer[1].hausdorff_distance(enclave) < 0.015
    assert finer[0].equals(together[0]) and finer[2].equals(together[2])  # (the others untouched)
