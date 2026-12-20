"""Outlines stored by delta (tools/atlas.py's delta, encoded; data.typ's points-of, the geometry
plugin's own reading): a ring or a line flat, its first point, then each point's difference to
the one before; read back, the same points, the same maps."""

import sys
from pathlib import Path

import cbor2
from atlas_typst import PAST, atlas_folder, internals, with_rings

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_archives
import atlas_shapes
import atlas_world


def test_a_ring_stored_by_delta_and_read_back():
    ring = [[948, 4281], [945, 4266], [953, 4255], [-17900, -50]]
    assert atlas_archives.delta(ring) == [948, 4281, -3, -15, 8, -11, -18853, -4305]
    assert atlas_archives.undelta(atlas_archives.delta(ring)) == ring
    assert atlas_archives.delta([]) == [] and atlas_archives.undelta([]) == []


def test_a_build_writes_every_outline_by_delta_and_nothing_else():
    """The places' rings ("r", at any depth: a layer's states, a country's regions) and lines
    ("l"), and a file of rings by code (coarse.cbor); every other value as it was."""
    ring = [[1, 2], [3, 5], [2, 2]]
    data = {
        "scale": 100,
        "countries": {"FRA": {"n": ["France"], "b": [1, 2, 3, 5], "r": [ring], "at": [[2, 3]]}},
        "lakes": [{"r": [ring, ring]}],
        "units": [{"l": [ring], "k": ["x"]}],
    }
    shipped = cbor2.loads(atlas_archives._outlines(data))
    assert shipped["countries"]["FRA"]["r"] == [[1, 2, 2, 3, -1, -3]]
    assert shipped["countries"]["FRA"]["b"] == [1, 2, 3, 5] and shipped["countries"]["FRA"]["at"] == [[2, 3]]
    assert shipped["lakes"][0]["r"] == [[1, 2, 2, 3, -1, -3]] * 2 and shipped["units"][0]["l"] == [[1, 2, 2, 3, -1, -3]]
    assert cbor2.loads(atlas_archives._outlines({"FRA": [ring]}, outlines=True)) == {"FRA": [[1, 2, 2, 3, -1, -3]]}


def test_the_packages_ship_their_outlines_by_delta():
    """The data as shipped (both packages): flat rings, a third lighter (the nested points
    were 8.6 MB in the present's files, 5.6 by delta)."""
    present, past = atlas_folder(), atlas_folder(PAST)
    france = cbor2.loads((present / "atlas.cbor").read_bytes())["countries"]["FRA"]["r"][0]
    assert all(isinstance(v, int) for v in france)
    river = cbor2.loads((present / "rivers.cbor").read_bytes())[0]["l"][0]
    assert all(isinstance(v, int) for v in river)
    layer = with_rings(past / "borders" / "1914.cbor", cbor2.loads((past / "borders" / "1914.cbor").read_bytes()))
    assert all(isinstance(v, int) for arc in layer["arcs"] for v in arc)
    regions = cbor2.loads((present / "regions" / "FRA.cbor").read_bytes())
    assert all(isinstance(v, int) for arc in regions["arcs"] for v in arc)


def test_lib_reads_a_ring_back_as_the_build_wrote_it():
    ring = [[948, 4281], [945, 4266], [953, 4255], [-17900, -50]]
    flat = ", ".join(map(str, atlas_archives.delta(ring)))
    assert internals(f"#metadata(points-of(({flat},))) <found>") == ring
    # (the atlas's own: France as a map draws it, its first point the one stored first)
    first = internals('#metadata(points-of(country-rings(atlas().countries.at("FRA")).first()).first()) <found>')
    stored = cbor2.loads((atlas_folder() / "atlas.cbor").read_bytes())["countries"]["FRA"]["r"][0][:2]
    assert first == stored


def test_a_countrys_outline_the_one_its_regions_make():
    """A country's outline when its regions are drawn: the outer rings of their union, their
    common border gone, their outer points kept (two squares side by side: one rectangle, its
    points the squares'); a speck too small to see left out, as a region's is."""
    import shapely

    left, right = shapely.box(0, 0, 1, 1), shapely.box(1, 0, 2, 1)
    speck = shapely.box(5, 5, 5.001, 5.001)
    (ring,) = atlas_world.outer_rings([left, right, speck], 0.03)
    corners = {(x / atlas_shapes.SCALE, y / atlas_shapes.SCALE) for x, y in ring}
    assert corners >= {(0, 0), (2, 0), (2, 1), (0, 1)} and corners <= {(0, 0), (1, 0), (2, 0), (2, 1), (1, 1), (0, 1)}


def test_the_packages_ship_their_data_in_cbor():
    """Every data file CBOR (Typst's cbor reads it: 45 % lighter than JSON's text), holding what
    JSON held (a key text, a tuple a list); icons.json alone JSON, committed in the package's
    folder (tools/icons.py), its changes read in a diff."""
    assert cbor2.loads(atlas_archives._data({"a": (1, 2), 3: [1.5, None, True, "é"]})) == {
        "a": [1, 2],
        "3": [1.5, None, True, "é"],
    }
    for folder in (atlas_folder(), atlas_folder(PAST)):
        data = [p for p in folder.rglob("*") if p.suffix in (".json", ".cbor")]
        assert [p.name for p in data if p.suffix == ".json"] == (["icons.json"] if folder == atlas_folder() else [])
        for path in data:
            if path.suffix == ".cbor":
                assert isinstance(cbor2.loads(path.read_bytes()), (dict, list)), path


def test_the_geometry_plugin_reads_a_ring_by_delta_as_its_points():
    """A ring by delta handed to the geometry plugin as stored (Typst never reading it back): the
    plugin's answers the same as for its points, whatever it is asked (points within it, its
    size for the largest first, its lines on the page); a size the box of some 24 of its points,
    every n / 24th (draw.typ's largest-first)."""
    ring = [[(i * 37) % 101 - 50, (i * i * 13) % 89 - 40] for i in range(60)] + [[948, 4281], [-17900, -50]]
    flat = "(" + ", ".join(map(str, atlas_archives.delta(ring))) + ",)"
    points = "(" + ", ".join(f"({x}, {y})" for x, y in ring) + ",)"
    found = internals(
        f"""
#let config = cbor.encode((plane: false, projection: "equirectangular", sign: 1, s: atlas-scale,
  consts: (rad: 0, deg: 0, big: 0, n: 0, c: 0, r0: 0, middle: 0, lon0: 0, sin1: 0, cos1: 0, a1: 0, a2: 0, a3: 0,
  a4: 0, mm: 0), k: 1, x0: 0, y0: 0, unit: 1pt / RAW, step: 1, fx0: -1e9, fx1: 1e9, fy0: -1e9, fy1: 1e9))
#let asked(ring) = (
  within-rings((ring,), ((0, 0), (10, 10), (-30, 5), (500, 2000))),
  eval(str(geometry.sizes(cbor.encode((ring,))))),
  repr(eval(str(geometry.lines(config, cbor.encode(((k: "cut", l: (ring,)),)))), scope: (r: RAW))),
)
#metadata((asked({flat}), asked({points}))) <found>
"""
    )
    assert found[0] == found[1]
    some = ring[:: len(ring) // 24]
    xs, ys = [x for x, _ in some], [y for _, y in some]
    assert found[0][1][0] == -(max(xs) - min(xs)) * (max(ys) - min(ys))
