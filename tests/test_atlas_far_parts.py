"""tools/atlas.py's far parts of a country on made-up divisions (no sources needed): one across
the 180th meridian found far, as the others; one like the country's main land drawn whenever the
country is, an overseas one only when asked."""

import sys
from pathlib import Path

import shapely
from shapely.geometry import mapping

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas_shapes
import atlas_world


def _division(name: str, geometry, region: str, kind: str = "State") -> dict:
    """A first-level division of a made-up country, as Natural Earth's regions hold it."""
    return {
        "type": "Feature",
        "geometry": mapping(geometry),
        "properties": {"adm0_a3": "AAA", "name": name, "region": region, "type_en": kind, "iso_3166_2": "AA-" + name},
    }


def _far_parts() -> dict:
    """A country of five states in two regions (West, East) on its main land; far from it a
    state of the West across the 180th meridian (cut there, as Natural Earth cuts Alaska's
    Aleutians), an archipelago, a state of the West too, and an overseas department."""
    main = [
        _division(f"M{i}", shapely.box(-120 + 10 * i, 30, -110 + 10 * i, 45), "West" if i < 2 else "East")
        for i in range(5)
    ]
    across = shapely.MultiPolygon([shapely.box(-180, 55, -160, 65), shapely.box(175, 47, 180, 49)])
    admin1 = {
        "features": [
            *main,
            _division("Northland", across, "West"),
            _division("Isles", shapely.box(-160, 18, -155, 22), "West"),
            _division("Overseas", shapely.box(-62, 15, -61, 16), "Overseas", "Overseas department"),
        ]
    }
    country = {"n": ["Aland"], "k": ["aland"], "f": [-12000, 3000, -7000, 4500], "b": [-18000, 1500, -6100, 7000]}
    found = atlas_world.territories(admin1, {"AAA": country}, {}, {"features": []})
    return {c["n"][0]: c for c in found.values()}


def test_a_far_part_across_the_180th_meridian_is_far():
    """A state far from its country's main land, across the 180th meridian (Alaska, its
    Aleutians beyond it): a far part like any other, in one piece on its larger part's side.
    Its bounds were the whole world's width, its islands beyond the meridian less than 3° from
    the main land's latitudes: never far, Alaska drawn with the contiguous states, in no inset."""
    parts = _far_parts()
    assert "Northland" in parts
    (x0, _, x1, _) = parts["Northland"]["b"]
    assert x0 < -180 * atlas_shapes.SCALE and x1 <= -160 * atlas_shapes.SCALE


def test_a_far_part_like_the_main_land_drawn_whenever_its_country_is():
    """A far state in a region of the country's main land, of its states' kind (Alaska and
    Hawaii among the West's states): drawn whenever its country is ("w"); an overseas
    department, in a region of its own, of another kind: only when asked."""
    parts = _far_parts()
    assert "w" in parts["Northland"] and "w" in parts["Isles"]
    assert "w" not in parts["Overseas"]
