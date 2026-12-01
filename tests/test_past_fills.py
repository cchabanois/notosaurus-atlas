"""tools/atlas-past-fills.json: the land OpenHistoricalMap leaves to no state is filled from it:
each state OHM lacks made of today's countries and divisions (Natural Earth's), or that land
joined to OHM's state that held it. historical-basemaps (GPL-3.0) is read by no build any more."""

import sys
from pathlib import Path

import pytest
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas

FILLS = atlas.past_fills()


def test_every_layer_filled_from_the_file():
    assert sorted(map(int, FILLS)) == sorted(atlas.LAYERS)


def test_the_history_package_free_of_historical_basemaps():
    """historical-basemaps (GPL-3.0) is read by no build: the history package is MIT for its
    code, CC0 and public domain for its data, and ships no GPL licence; the build reads no file
    of it (its pin refused: tests/test_atlas_sources.py)."""
    import tomllib

    package = atlas.PACKAGES[atlas.PAST]
    manifest = tomllib.loads((package / "typst.toml").read_text(encoding="utf-8"))
    assert manifest["package"]["license"] == "MIT AND CC0-1.0"
    assert not (package / "LICENSE-historical-basemaps").exists()
    assert all("historical-basemaps" not in name for name in atlas.SHIPPED[atlas.PAST])
    source = (Path(atlas.__file__)).read_text(encoding="utf-8")
    assert "aourednik" not in source


@pytest.mark.parametrize("year", sorted(FILLS))
def test_each_fill_a_state_or_land_joined_its_source_said(year):
    """A state OHM lacks: its Wikidata item, its English name, its land; or land joined to OHM's
    state (`join`); each with what its borders and date were checked against."""
    for fill in FILLS[year]:
        assert fill["land"] and all(isinstance(code, str) for code in fill["land"]), fill
        assert fill.get("source"), fill
        if "join" in fill:
            assert "item" not in fill and "en" not in fill, fill
        else:
            assert fill["item"].startswith("Q") and fill["en"], fill
        if "ruler" in fill:
            assert atlas.empire_of(fill["ruler"]) is not None, fill  # (an EMPIRES name)
        if "within" in fill:
            west, south, east, north = fill["within"]
            assert west < east and south < north, fill


def _ohm_state(name: str, box: tuple) -> dict:
    """An OHM state as Overpass answers it: its tags, its outer way's points."""
    x0, y0, x1, y1 = box
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return {
        "tags": {"name:en": name, "start_date": "1900", "boundary": "administrative", "admin_level": "2"},
        "members": [{"type": "way", "role": "outer", "geometry": [{"lon": x, "lat": y} for x, y in ring]}],
    }


def _drawn(found: dict, name: str):
    """A state's land as the atlas keeps it (hundredths of a degree, back to degrees)."""
    (entry,) = [c for c in found["countries"].values() if name in c["n"]]
    return shapely.union_all([shapely.Polygon([(x / atlas.SCALE, y / atlas.SCALE) for x, y in r]) for r in entry["r"]])


def test_a_fill_takes_only_the_land_left_to_none():
    """OHM's borders never moved: a fill takes, within its pieces, only the land OHM leaves to
    none; land joined goes to OHM's state named."""
    country = shapely.box(0, 0, 4, 2)  # today's country: OHM holds its western quarter
    ohm = {"elements": [_ohm_state("Held", (0, 0, 1, 2))]}
    pieces = {"AAA": shapely.box(0, 0, 3, 2), "BBB": shapely.box(3, 0, 4, 2)}
    fills = [
        {"item": "Q1", "en": "Filled", "land": ["AAA"], "source": "a test"},
        {"join": "Held", "land": ["BBB"], "source": "a test"},
    ]
    named = {"items": {}, "articles": {}}
    found = atlas.past_states(1946, ohm, named, {}, [(["Somewhere"], country)], fills, pieces)
    filled, held = _drawn(found, "Filled"), _drawn(found, "Held")
    assert filled.area == pytest.approx(4, rel=0.02)  # (1 to 3: not OHM's quarter)
    assert filled.bounds[0] == pytest.approx(1, abs=0.02)
    assert held.area == pytest.approx(4, rel=0.02)  # its quarter and the land joined to it


def test_a_fill_on_land_ohm_holds_says_so():
    """A fill whose land OHM holds now (its database grew): the build stops, saying which."""
    ohm = {"elements": [_ohm_state("Held", (0, 0, 2, 2))]}
    fills = [{"item": "Q1", "en": "Filled", "land": ["AAA"], "source": "a test"}]
    with pytest.raises(ValueError, match="Filled"):
        atlas.past_states(
            1946,
            ohm,
            {"items": {}, "articles": {}},
            {},
            [(["Here"], shapely.box(0, 0, 2, 2))],
            fills,
            {"AAA": shapely.box(0, 0, 2, 2)},
        )
