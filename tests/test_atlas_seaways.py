"""The sea ways' choices (tools/atlas_seaways.py) the same on every machine: numpy's cos, arctan2
and hypot differ in their last bits from one processor's instructions to another's, and its
default sort orders equal values differently (CI's ways.cbor had 20 ports' nodes other than a
laptop's). Ties go by the nodes' numbers, a direction on a cone's edge to one cone, whatever
the last bits (no sources needed)."""

import math
import sys
from pathlib import Path

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from atlas_seaways import SEA_CONES, SeaNodes, _cones, _exact, ports, sea_land


def test_a_ports_nearest_nodes_as_far_go_by_their_number():
    """A port seeing no node (in a lagoon: land all round it) takes its three nearest: four as
    far (each side of it), and a thousand far off, the three with the lowest numbers. numpy's
    default sort gave others on a laptop (AVX2: 999 first) than on another processor."""
    ring = shapely.Point(0, 0).buffer(0.3).difference(shapely.Point(0, 0).buffer(0.2))
    sea = sea_land([ring])
    count = 1000
    nodes = [(40 + i / 100, 0.0) for i in range(count)]
    tied = [1, count // 3, count // 2, count - 1]
    for k, (x, y) in zip(tied, [(0.5, 0.0), (-0.5, 0.0), (0.0, 0.5), (0.0, -0.5)], strict=True):
        nodes[k] = (x, y)
    points = shapely.points(nodes)
    ways = SeaNodes(nodes, np.array(nodes), points, shapely.STRtree(points))
    assert ports(sea, ways, [(0.0, 0.0)]) == [[0, 0, *tied[:3]]]


def test_a_direction_on_a_cones_edge_is_in_one_cone():
    """A node due east, due north, or on any other cone's edge, its angle a last bit either side
    (another processor's arctan2): in the cone after the edge, the same each time. Due west (the
    angle ±π, the first cone's edge) in the first."""
    for k in range(SEA_CONES):
        angle = -math.pi + 2 * math.pi * k / SEA_CONES
        ex, ey = math.cos(angle), math.sin(angle)
        nudged = [(np.nextafter(ex, side), ey) for side in (-2.0, 2.0)] + [
            (ex, np.nextafter(ey, side)) for side in (-2.0, 2.0)
        ]
        cones = _cones(np.array([ex] + [x for x, _ in nudged]), np.array([ey] + [y for _, y in nudged]))
        assert set(cones.tolist()) == {k}, (k, cones)
    assert _cones(np.array([-1.0, -1.0, -1.0]), np.array([0.0, -0.0, 1e-17])).tolist() == [0, 0, 0]


def test_distances_a_last_bit_apart_are_as_far():
    """Two distances one numpy computes a last bit apart (two nodes mirrored, a lane of its
    vector instructions and its scalar tail): one value, the tie then decided by the nodes'
    numbers; distances a hair more apart still told apart."""
    for d in (0.0099999999999909051, 0.11258814359594314, 1.0, 9.99):
        assert _exact(np.nextafter(d, 0)) == _exact(d) == _exact(np.nextafter(d, 2 * d))
    assert _exact(0.1125881) < _exact(0.1125882)
