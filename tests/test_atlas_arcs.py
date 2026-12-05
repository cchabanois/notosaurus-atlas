"""Rings stored in arcs (tools/atlas.py's arced, TopoJSON's way): a border two rings share
stored once, each ring the arcs it is made of; read back (data.typ's arced, atlas_typst's
the same in Python), every ring the points it was made of, from the same first point, the same
way round: the same maps."""

import sys
from pathlib import Path

import cbor2
from atlas_typst import PAST, arced, atlas_folder, internals, read_data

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
    back in Typst) are the ones read back here, the arcs gone (the outline its rings); the file
    ships them in arcs."""
    shipped = cbor2.loads((atlas_folder() / "regions" / "FRA.cbor").read_bytes())
    assert "arcs" in shipped and all(isinstance(r, list) for r in shipped["units"][0]["r"])
    drawn = internals('#metadata(regions-file("FRA")) <found>')
    read = read_data(atlas_folder() / "regions" / "FRA.cbor")
    assert drawn == read | {"outline": read["outline"]["r"]}


def test_a_past_periods_arcs_shared_across_states_and_years():
    """A past period's table: a border two states share, and a state's outline from one year
    to the next where it did not move, stored once (the 1914 period: its arcs hold far fewer
    points than its rings)."""
    table = cbor2.loads((atlas_folder(PAST) / "borders" / "rings-1914.cbor").read_bytes())
    rings = arced(table["arcs"], [{"r": table["rings"]}])[0]["r"]
    assert sum(len(arc) for arc in table["arcs"]) // 2 < 0.6 * sum(len(r) for r in rings)
    assert _back(rings) == rings
