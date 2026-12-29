"""tools/atlas-past-fills.json: the land OpenHistoricalMap leaves to no state is filled from it:
each state OHM lacks made of today's countries and divisions (Natural Earth's), or that land
joined to OHM's state that held it. historical-basemaps (GPL-3.0) is read by no build any more."""

import sys
from pathlib import Path

import pytest
import shapely
from atlas_typst import land

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import atlas
import atlas_archives
import atlas_cache
import atlas_past
import atlas_shapes

FILLS = atlas.past_fills()


def test_every_layer_filled_from_the_file():
    assert sorted(map(int, FILLS)) == sorted(atlas_past.LAYERS)


def test_the_history_package_free_of_historical_basemaps():
    """historical-basemaps (GPL-3.0) is read by no build: the history package is MIT for its
    code, CC0 and public domain for its data, and ships no GPL licence; the build reads no file
    of it (its pin refused: tests/test_atlas_sources.py)."""
    import tomllib

    package = atlas_archives.PACKAGES[atlas_archives.PAST]
    manifest = tomllib.loads((package / "typst.toml").read_text(encoding="utf-8"))
    assert manifest["package"]["license"] == "MIT AND CC0-1.0 AND CC-BY-4.0 AND CC-BY-3.0-IGO"
    assert not (package / "LICENSE-historical-basemaps").exists()
    assert all("historical-basemaps" not in name for name in atlas_archives.SHIPPED[atlas_archives.PAST])
    source = "".join(p.read_text(encoding="utf-8") for p in Path(atlas.__file__).parent.glob("atlas*.py"))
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
            assert atlas_past.empire_of(fill["ruler"]) is not None, fill  # (an EMPIRES name)
        if "within" in fill:
            west, south, east, north = fill["within"]
            assert west < east and south < north, fill


def _ohm_state(name: str, box: tuple) -> dict:
    """An OHM state as Overpass answers it: its tags, its outer way's points."""
    x0, y0, x1, y1 = box
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return {
        "id": 0,
        "tags": {"name:en": name, "start_date": "1900", "boundary": "administrative", "admin_level": "2"},
        "members": [{"type": "way", "role": "outer", "geometry": [{"lon": x, "lat": y} for x, y in ring]}],
    }


def _drawn(found: dict, name: str):
    """A state's land as the atlas keeps it (hundredths of a degree, back to degrees)."""
    (entry,) = [c for c in found["countries"].values() if name in c["n"]]
    return land(entry["r"], atlas_shapes.SCALE)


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
    found = atlas_past.past_states(1946, ohm, named, {}, [(["Somewhere"], country)], fills, pieces)
    filled, held = _drawn(found, "Filled"), _drawn(found, "Held")
    assert filled.area == pytest.approx(4, rel=0.02)  # (1 to 3: not OHM's quarter)
    assert filled.bounds[0] == pytest.approx(1, abs=0.02)
    assert held.area == pytest.approx(4, rel=0.02)  # its quarter and the land joined to it


def test_a_fill_takes_from_the_state_ohm_gives_its_land_by_mistake():
    """`from`: the land of OHM's state named is taken from it as well as the land left to none (the
    Punjab, the Company's in OHM while the Sikhs held it); a state OHM lacks, said."""
    ohm = {"elements": [_ohm_state("Held", (0, 0, 2, 2))]}
    named, nations = {"items": {}, "articles": {}}, [(["Somewhere"], shapely.box(0, 0, 4, 2))]
    pieces = {"AAA": shapely.box(1, 0, 3, 2)}
    fill = {"item": "Q1", "en": "Filled", "land": ["AAA"], "from": "Held", "source": "a test"}
    found = atlas_past.past_states(1946, ohm, named, {}, nations, [fill], pieces)
    assert _drawn(found, "Filled").area == pytest.approx(4, rel=0.02)
    assert _drawn(found, "Held").bounds[2] == pytest.approx(1, abs=0.02)
    with pytest.raises(ValueError, match="no state Other"):
        atlas_past.past_states(1946, ohm, named, {}, nations, [{**fill, "from": "Other"}], pieces)


def test_land_two_states_claimed_given_to_neither(monkeypatch):
    """OHM gives Texas the land Mexico claimed too (one item): DISPUTED's, taken from Texas alone,
    no state's; another state's land within it stays its own."""
    texas, claim, other = (
        _ohm_state("Texas", (0, 0, 4, 2)),
        _ohm_state("Claim", (2, 0, 4, 2)),
        _ohm_state("Other", (3, 0, 4, 1)),
    )
    for n, state in enumerate((texas, claim, other)):
        state["id"] = n
        state["tags"]["wikidata"] = "Q2" if state is other else "Q1"
    monkeypatch.setattr(atlas_past, "DISPUTED", {1})
    nations = [(["Somewhere"], shapely.box(0, 0, 4, 2))]
    found = atlas_past.past_states(
        1946, {"elements": [texas, claim, other]}, {"items": {}, "articles": {}}, {}, nations
    )
    assert _drawn(found, "Texas").bounds[2] == pytest.approx(2, abs=0.02)
    assert _drawn(found, "Other").area == pytest.approx(1, rel=0.03)
    assert not any("Claim" in c["n"] for c in found["countries"].values())


def test_a_fill_on_land_ohm_holds_says_so():
    """A fill whose land OHM holds now (its database grew): the build stops, saying which."""
    ohm = {"elements": [_ohm_state("Held", (0, 0, 2, 2))]}
    fills = [{"item": "Q1", "en": "Filled", "land": ["AAA"], "source": "a test"}]
    with pytest.raises(ValueError, match="Filled"):
        atlas_past.past_states(
            1946,
            ohm,
            {"items": {}, "articles": {}},
            {},
            [(["Here"], shapely.box(0, 0, 2, 2))],
            fills,
            {"AAA": shapely.box(0, 0, 2, 2)},
        )


def _tagged(kind: str, ident: int, **tags: str) -> dict:
    return {"type": kind, "id": ident, "tags": {"name:en": f"{kind} {ident}", **tags}}


KNOWN = {
    "cc0": ["cc0", "cc0-1.0"],
    "sources": [
        {"credit": "Agency A", "licence": "CC-BY-4.0", "url": "https://a.example", "match": ["a.example"]},
        {"credit": "Board B via HDX", "licence": "CC-BY-3.0-IGO", "url": "https://hdx", "match": ["cod-ab-b"]},
    ],
}


def test_ohm_data_of_a_licence_of_its_own_credited_by_its_source():
    """OpenHistoricalMap is CC0 unless a feature says otherwise (its license or source:license
    tag): a way of a source credited takes that source's licence and credit whatever its tag
    says (HDX's COD-AB tagged "CCO 4.0" are CC BY-IGO); CC0 of no source known, and no tag,
    owe nothing; another licence of no source known stops the build, saying which."""
    layer = {"elements": [_tagged("relation", 1, license="CC0-1.0"), _tagged("relation", 2)]}
    ways = {
        "elements": [
            _tagged("way", 10, license="CC-BY 4.0", source="https://a.example/limits"),
            _tagged("way", 11, license="CCO 4.0", **{"source:geometry": "https://hdx/dataset/cod-ab-b"}),
            _tagged("way", 12, license="cc0"),
        ]
    }
    assert atlas_past.ohm_credits(ways, KNOWN, layer) == [
        ("CC-BY-3.0-IGO", "Board B via HDX"),
        ("CC-BY-4.0", "Agency A"),
    ]
    assert atlas_past.ohm_credits({"elements": []}, KNOWN, layer) == []
    unknown = {"elements": [_tagged("way", 13, license="CC-BY-SA-4.0", source="Somewhere")]}
    with pytest.raises(ValueError, match=r"way 13 'way 13': CC-BY-SA-4.0 \(source 'Somewhere'\)"):
        atlas_past.ohm_credits(unknown, KNOWN, layer)


def test_the_ways_licences_asked_of_every_layers_states():
    """The ways' licences asked once for every layer's states (their ids, each once, in order),
    their tags only."""
    query = atlas_past.ohm_ways_licensed_query({1815: "12,3", 1866: "3,7"})
    assert query == 'rel(id:3,7,12)->.s;(way(r.s)["license"];way(r.s)["source:license"];);out tags;'


def test_the_history_package_credits_every_source_its_data_owes():
    """Every source tools/atlas-ohm-licences.json credits: its licence in the history package's
    typst.toml, its text shipped (LICENSE-<id>), its credit in its NOTICE; the build checks the
    same of the sources its data uses (check_ohm_credited), stopping when one is lacking."""
    known = atlas_past.ohm_licences()
    used = sorted({(s["licence"], s["credit"]) for s in known["sources"]})
    atlas_past.check_ohm_credited(used)
    with pytest.raises(SystemExit, match=r"'Nobody': in NOTICE"):
        atlas_past.check_ohm_credited([*used, ("CC-BY-4.0", "Nobody")])
    with pytest.raises(SystemExit, match=r"CC-BY-SA-4.0: in typst.toml's license"):
        atlas_past.check_ohm_credited([("CC-BY-SA-4.0", known["sources"][0]["credit"])])


@pytest.mark.parametrize(
    ("stage", "changed"),
    [("states_written", {"_past_written"}), ("filled", {"_past_filled"}), ("ohm_states", {"_past_found"})],
)
def test_a_past_years_stage_changed_keys_only_its_step_anew(monkeypatch, stage, changed):
    """A past year is three steps, `past_states`' stages: its states found (`_past_found`),
    filled (`_past_filled`), written (`_past_written`). A change to a stage's code keys its step
    anew, never another's: the writing changed, the year's states are not found nor filled again
    (a step after it made again by its input's key, as ever)."""
    steps = ("_past_found", "_past_filled", "_past_written")
    before = {step: atlas_cache.code_key(getattr(atlas, step)) for step in steps}
    monkeypatch.setattr(atlas_past, stage, atlas_past.ruled_by)  # (another code, of the stages' module)
    after = {step: atlas_cache.code_key(getattr(atlas, step)) for step in steps}
    assert {step for step in steps if after[step] != before[step]} == changed
