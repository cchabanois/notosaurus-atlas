"""Rings stored in arcs (tools/atlas.py's arced, TopoJSON's way): a border two rings share
stored once, each ring the arcs it is made of; read back (data.typ's arced, atlas_typst's
the same in Python), every ring the points it was made of, from the same first point, the same
way round: the same maps."""

import itertools
import sys
from pathlib import Path

import cbor2
from atlas_typst import PAST, _points, arced, atlas_folder, internals, read_data, unpacked

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_archives


def _back(rings: list) -> list:
    """Rings stored in arcs (atlas_archives.arced), read back as the packages read them."""
    flat, refs = atlas_archives.arced(rings)
    return arced(flat, [{"r": refs}])[0]["r"]


def test_two_neighbours_border_stored_once():
    """Two squares side by side (their common side the same points, one going up, the other
    down) and an island: the common side one arc, the second square going back along it (~i);
    every ring read back the same, from its own first point."""
    left = [[0, 0], [10, 0], [10, 5], [10, 10], [0, 10]]
    right = [[10, 10], [10, 5], [10, 0], [20, 0], [20, 10]]
    island = [[30, 30], [31, 30], [31, 31]]
    flat, refs = atlas_archives.arced([left, right, island])
    assert _back([left, right, island]) == [left, right, island]
    # (the common side, (10, 0) (10, 5) (10, 10), one arc: the left square's three, the
    # right's two, one of them that side backwards, the island's one)
    assert [len(r) for r in refs] == [3, 2, 1] and len(flat) == 5
    assert refs[1][0] == ~refs[0][1]


def test_a_ring_starting_within_a_shared_stretch_and_one_touching_itself():
    """A ring whose first point is in the middle of a border it shares (its start kept: cut
    there), a ring passing twice through one point, a ring the same as another backwards:
    each read back as it was."""
    a = [[0, 0], [4, 0], [4, 4], [4, 8], [0, 8]]
    b = [[4, 4], [4, 0], [8, 0], [8, 8], [4, 8]]  # (its first point, (4, 4), on a's side)
    eight = [[0, 0], [2, 2], [4, 0], [4, 4], [2, 2], [0, 4]]
    back = a[::-1]
    rings = [a, b, eight, back, [[5, 5]], [[6, 6], [7, 7]]]
    assert _back(rings) == rings


def test_the_atlas_rings_read_back_from_their_arcs():
    """The atlas's own coverages, its countries' coarse outlines and France's and the United
    States' regions as built (their points as shipped), in arcs and back: the same rings, and
    fewer points stored."""
    folder = atlas_folder()
    coarse = [r for rings in read_data(folder / "coarse.cbor").values() for r in rings]
    assert _back(coarse) == coarse
    for code in ("FRA", "USA"):
        file = read_data(folder / "regions" / f"{code}.cbor")
        rings = [r for place in (*file["units"], *file["groups"], file["outline"]) for r in place["r"]]
        flat, _ = atlas_archives.arced(rings)
        assert _back(rings) == rings
        assert sum(len(arc) for arc in flat) // 2 < 0.9 * sum(len(r) for r in rings), code


def test_typst_reads_a_regions_file_as_python_does():
    """A country's regions as the map reads them (data.typ's regions-file: its arcs read
    back by the geometry plugin, each ring by delta) are the ones read back here, the arcs gone
    (the outline its rings); the file ships them in arcs."""
    shipped = cbor2.loads((atlas_folder() / "regions" / "FRA.cbor").read_bytes())
    assert "arcs" in shipped and all(isinstance(r, list) for r in shipped["units"][0]["r"])
    drawn = internals('#metadata(regions-file("FRA")) <found>')
    drawn = unpacked(drawn) | {"outline": [_points(r) for r in drawn["outline"]]}
    read = read_data(atlas_folder() / "regions" / "FRA.cbor")
    assert drawn == read | {"outline": read["outline"]["r"]}


def test_a_past_periods_arcs_shared_across_states_and_years():
    """A past period's table: a border two states share, and a state's outline from one year
    to the next where it did not move, stored once (1880's: its arcs hold far fewer points than
    its rings)."""
    borders = atlas_folder(PAST) / "borders"
    named = cbor2.loads((borders / "1880.cbor").read_bytes())["rings"]
    table = cbor2.loads((borders / f"{named}.cbor").read_bytes())
    rings = arced(table["arcs"], [{"r": table["rings"]}])[0]["r"]
    assert sum(len(arc) for arc in table["arcs"]) // 2 < 0.6 * sum(len(r) for r in rings)
    assert _back(rings) == rings


def test_a_country_s_fine_outlines_stored_in_arcs_and_read_back():
    """A country's outlines for a regional map as the build ships them (arced_fine): its own
    rings ("r") and the waters they close ("w"), its units' and groups' ("u", "g"), their outline
    ("o") and the waters it closes ("h"), in arcs, the file's keys kept; read back, every ring
    the points it was made of, a border shared by a unit, its group and the outline stored once."""
    left = [[0, 0], [10, 0], [10, 5], [10, 10], [0, 10]]
    right = [[10, 10], [10, 5], [10, 0], [20, 0], [20, 10]]
    whole = [[0, 0], [10, 0], [20, 0], [20, 10], [10, 10], [0, 10]]
    lake = [[2, 2], [4, 2], [4, 4]]
    inlet = [[12, 2], [14, 2], [14, 4]]
    found = {
        "r": [whole],
        "w": {"r": [inlet]},
        "u": [{"r": [left]}, {"r": [right]}],
        "g": [{"r": [whole]}],
        "o": {"r": [whole]},
        "h": {"r": [lake]},
    }
    shipped = atlas_archives.arced_fine(found)
    assert set(shipped) == {"arcs", *found}
    assert read_data_of(shipped) == found
    # (the outline's six points and the common side's three, the lake's and the inlet's three:
    # once each, their arcs' ends twice)
    rings = (whole, inlet, left, right, whole, whole, lake)
    assert sum(len(arc) for arc in shipped["arcs"]) // 2 < sum(len(r) for r in rings)
    # (the country's own rings' and waters' arcs first: fine-outline reads those alone)
    own = [*shipped["r"], *shipped["w"]["r"]]
    assert {i if i >= 0 else ~i for ring in own for i in ring} == set(range(sum(map(len, own))))


def read_data_of(shipped: dict) -> dict:
    """A fine/<code>.cbor's data as shipped, read back as the tests read the file."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "fine" / "XXX.cbor"
        path.parent.mkdir()
        path.write_bytes(cbor2.dumps(shipped))
        return read_data(path)


def _arcs_points(flat: list) -> list:
    """The arcs' points (each by delta from the one before, the arcs one after the other)."""
    out, x, y = [], 0, 0
    for arc in flat:
        points = []
        for i in range(0, len(arc), 2):
            x, y = x + arc[i], y + arc[i + 1]
            points.append((x, y))
        out.append(points)
    return out


def test_each_fine_file_stores_each_border_once():
    """Every fine/<code>.cbor in arcs: no edge (two points one after the other) stored twice in
    a file, a border between two départements, their régions' and France's own, once; the
    country's own rings' arcs first (fine-outline reads only those); France's rings on some a
    third of their points."""
    folder = atlas_folder()
    for code in read_data(folder / "atlas.cbor")["fine"]:
        shipped = cbor2.loads((folder / "fine" / f"{code}.cbor").read_bytes())
        assert "arcs" in shipped, code
        edges = [frozenset(e) for arc in _arcs_points(shipped["arcs"]) for e in itertools.pairwise(arc)]
        assert len(edges) == len(set(edges)), code
        own = {i if i >= 0 else ~i for ring in shipped.get("r", []) for i in ring}
        assert own == set(range(len(own))), code
    rings = read_data(folder / "fine" / "FRA.cbor")
    points = sum(len(r) for k in ("u", "g") for place in rings[k] for r in place["r"])
    points += sum(len(r) for r in rings["r"] + rings["o"]["r"])
    stored = sum(len(arc) for arc in cbor2.loads((folder / "fine" / "FRA.cbor").read_bytes())["arcs"]) // 2
    assert stored < 0.4 * points, (stored, points)


def test_typst_reads_a_fine_file_as_python_does():
    """A country's fine outlines as the map reads them (data.typ's fine-outline and
    fine-regions: their arcs read back by the geometry plugin, only those a map needs, each ring
    by delta) are the ones read back here: Denmark's own rings, its regions' fine rings, outline
    and closed waters; on a frame around Bornholm, the region it meets (the Capital's) fine, the
    others regions/DNK.cbor's."""
    fine = read_data(atlas_folder() / "fine" / "DNK.cbor")
    regions = read_data(atlas_folder() / "regions" / "DNK.cbor")
    drawn = internals('#metadata((fine-outline("DNK"), fine-regions("DNK"))) <found>')
    assert [_points(r) for r in drawn[0]["r"]] == fine["r"]
    assert [_points(r) for r in drawn[0]["w"]] == fine.get("w", {}).get("r", [])
    assert [unpacked(u)["r"] for u in drawn[1]["units"]] == [u["r"] for u in fine["u"]]
    back = [[_points(r) for r in drawn[1][k]] for k in ("outline", "holes")]
    assert back == [fine["o"]["r"], fine["h"]["r"]]
    near = unpacked(internals('#metadata(fine-regions("DNK", near: (1460, 5490, 1520, 5520))) <found>'))
    met = [i for i, u in enumerate(regions["units"]) if "hovedstaden" in u["k"]]
    assert [u["r"] for u in near["units"]] == [
        own["r"] if i in met else back["r"]
        for i, (own, back) in enumerate(zip(fine["u"], regions["units"], strict=True))
    ]
    assert fine["u"][met[0]]["r"] != regions["units"][met[0]]["r"]
