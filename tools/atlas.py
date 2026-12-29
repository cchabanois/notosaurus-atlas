"""The atlas: the countries' outlines and their main cities from Natural Earth (public domain),
simplified, with the map function, as two Typst packages built together at one version (their
typst.toml in packages/<name>/, the only place to change it): dist/notosaurus-atlas-<version>.tar.gz
(today's world: packages/notosaurus-atlas/lib.typ, its data below) and
dist/notosaurus-atlas-history-<version>.tar.gz (the past: borders/<year>.cbor and history.cbor,
packages/notosaurus-atlas-history/lib.typ, a map that gives them to the present's). The archives
Notosaurus pins (its figures' "map" family). Nothing is downloaded when a map is drawn. Run again
to change the data or the functions (the version raised with them), then release the archives
(tools/release.sh).

Besides atlas.cbor (countries, cities, lakes: every map reads it), files a map reads only
when it asks for them: rivers.cbor, reliefs.cbor (mountains, deserts, plains, peninsulas,
islands; peaks, volcanoes and landforms at a point), waters.cbor (oceans, seas, gulfs,
straits, lakes: their short names too), regions/<country code>.cbor
(its first-level divisions, and the groups Natural Earth gives them: France's régions), ways.cbor
(the sea ways a map's routes go by, made from the countries' outlines: seaways; with the
ports, the capes and the canals routes and flows pass), elevation/<level>.cbor (the land's
altitude in classes, from NOAA's ETOPO 2022, CC0: tools/atlas_elevation.py, a map's
`elevation: true`; a regional map's in tiles, elevation/fine/<tile>.cbor, listed in
elevation/fine.cbor).

  python tools/atlas.py [folder] [--refresh-history] [--cache=<dir> | --no-cache] [--no-sources-cache] [--present-only]

--present-only: notosaurus-atlas alone, the past's states and the history package not made.

The sources' raw bytes (Natural Earth's, CLDR's, OpenHistoricalMap's
Overpass answers: some 150 MB a layer) are kept in `folder` when one is given, each by its
name; else in the machine's own sources folder ($XDG_CACHE_HOME, else ~/.cache, then
notosaurus-atlas-sources), each under a key of what pins it (its URL at a fixed version or
commit, the Overpass query at OHM_DATE): a pinned source is downloaded once per machine, a pin
changed downloads it anew. Written aside, then renamed (a build stopped leaves no half file).
--no-sources-cache: nothing kept, everything downloaded. A source the machine doesn't keep is
the release `sources`' first (tools/atlas_sources.py); ATLAS_SOURCES_RELEASE_ONLY=1 (the CI's):
the release's alone, never its server's (RELEASE_ONLY). Wikidata's answers are kept only in a
`folder` given (tools/atlas-*.json keep what a build needs from them).

A land Natural Earth draws its holder's that the United Nations recognise another country's
(RECOGNISED: Crimea, Western Sahara, the Golan, East Jerusalem, Natural Earth's DISPUTED areas)
given to that country, its towns and regions too (recognised_*).

Each step's result is kept (tools/atlas_cache.py) in ~/.cache/notosaurus-atlas (--cache=<dir>
another), by what it reads (the sources' bytes, what the steps before it made (their results'
sha256, not their keys: a step made again the same keeps those after it), the lists kept in
tools/) and its code (its function's, every helper's of tools/atlas*.py it reaches, the values of
the constants they read): a build redoes only the steps whose code or data changed, and writes
the archive a whole build would, byte for byte. A whole build takes some 25 minutes from an
empty cache (the past's 22 years, four at once, some 20 minutes; the sea ways some 2.5), 4 with
--present-only; nothing changed, 10 seconds; lib.typ alone changed, the same; a list of names,
the steps reading it. --no-cache: every step made, nothing kept. The
folder can be deleted at any time; it grows with each version of a step: a whole build keeps
some 400 MB in it, 120 with --present-only.

The regions' names in the page's languages from Wikidata (CC0), by their ISO 3166-2 codes, kept
in tools/atlas-regions.json (the codes it lacks asked; all of them again with --refresh-history).
A country's nations (the United Kingdom's Scotland, Wales…) are groups of its regions too, their
names from Wikidata kept in tools/atlas-nations.json the same way.
A country's far parts (its overseas departments, its archipelagos across the sea) are places of
their own in atlas.cbor ("t", "o" their country); the world's parts (UN M49) groups of countries
("areas"); names.cbor what a name the map refuses is otherwise (a region), history.cbor's states
the same for the past's states (a state of the past: the history's map says so).

notosaurus-atlas-history: borders/<year>.cbor, the states of each of LAYERS' days from
OpenHistoricalMap (CC0), as its database stood on OHM_DATE; the states it lacks made of Natural
Earth's countries and divisions (FILLS_FILE); each state by the sea with its nodes off its coast
(ways.cbor's, as a country's: seaways); history.cbor the layers' years; their names from
Wikidata (kept in
tools/atlas-borders.json, asked again with --refresh-history). OHM's answers are kept in
`folder`, when given (some 150 MB a layer).

The sources read from `folder` when it has them (by their names), else downloaded: Natural
Earth's and CLDR's at a fixed version. The places of history (HISTORY) are read from
tools/atlas-history.json, the sea's passages (PASSAGES: straits, channels, canals) from
tools/atlas-passages.json, the peaks' names and volcanoes (Natural Earth's elevation points,
PEAKS) and the landforms at a point (LANDFORMS) from tools/atlas-reliefs.json, committed: the
same atlas whatever day it is made; Wikidata is asked only for what the tools/atlas-*.json
files lack (HISTORY, PASSAGES, PEAKS or LANDFORMS changed, a region, a river, a state added),
all of it again with --refresh-history, which writes those files again.

Needs shapely (requirements.txt): regions simplified together, their borders shared (and stored
once, in arcs: arced); cbor2: the data files written in CBOR, which Typst reads (cbor), lighter
than JSON; rasterio: the elevation's relief model read and its classes traced.

This file holds the steps and build(); the code they run is beside it, by concern:
atlas_download.py (the sources: downloaded, kept, the places Wikidata gave), atlas_names.py
(names folded, in the page's languages), atlas_shapes.py (simplified, on the grid, across the
180th meridian, a wide frame's outlines), atlas_world.py (countries, cities, regions, far parts,
small lands, the world's parts), atlas_nature.py (rivers, lakes, reliefs, waters),
atlas_elevation.py (the elevation's tints), atlas_past.py
(the past's states, OpenHistoricalMap's), atlas_parts.py (the two Berlins, France's zones),
atlas_seaways.py (ways.cbor), atlas_archives.py (the packages' files, the data encoded, the archives written).
"""

import hashlib
import json
import os
import sys
import time
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import shapely
from atlas_archives import (
    PAST,
    PRESENT,
    ROOT,
    TARGET,
    arced_regions,
    check_packages,
    past_files,
    present_files,
    write_archives,
)
from atlas_cache import Cache, Node, Step
from atlas_download import SOURCE, Sources, fetch, history, passages, sources_for, usual_names
from atlas_elevation import (
    ETOPO,
    ETOPO_SHA256,
    ETOPO_URL,
    GLACIERS,
    ICE_SHELVES,
    LEVELS,
    checked_etopo,
    elevation_level,
    fine_band,
    fine_bands,
    fine_ice,
)
from atlas_nature import (
    _named_rivers,
    drawn_lakes,
    lake_rings,
    point_items,
    regional_rivers,
    relief_points,
    reliefs,
    reservoir_facts,
    reservoir_items,
    river_labels,
    rivers,
    rivers_to_sea,
    waters,
)
from atlas_parts import DEMARCATION, DEMARCATION_URL, ZONES_LAYER, berlin_rings, with_berlin, with_zones
from atlas_past import (
    FILLS_FILE,
    ITEMS,
    LAYERS,
    OHM,
    OHM_DATE,
    OHM_DATES,
    check_ohm_credited,
    ohm_credits,
    ohm_licences,
    ohm_tags,
    ohm_ways_licensed_query,
    on,
    overpass_checked,
    overpass_query,
    overpass_whole,
    past_filled,
    past_found,
    past_written,
    wikidata_items,
)
from atlas_seaways import CAPES, seaways
from atlas_shapes import FINE_TOLERANCE, coarsen
from atlas_world import (
    DISPUTED,
    areas,
    atlas,
    capital_items,
    country_nations,
    fine_outlines,
    fine_regions,
    fine_waters,
    finer_countries,
    nation_names,
    recognised_countries,
    recognised_places,
    recognised_regions,
    refine_small,
    region_codes,
    region_names,
    regions,
    small_lands,
    territories,
)
from shapely.geometry import shape

# The countries: 1:50m's list (which, their names and codes), 1:10m's shapes (finer_countries),
# the same scale as the regions, lakes and rivers drawn with them
COUNTRIES = "ne_50m_admin_0_countries.geojson"
COUNTRIES_10M = "ne_10m_admin_0_countries.geojson"
PLACES = "ne_10m_populated_places.geojson"  # 1:10m: the cities, their names in many languages
RIVERS = "ne_10m_rivers_lake_centerlines.geojson"  # the world's rivers, their names in English only
RIVERS_EUROPE = "ne_10m_rivers_europe.geojson"  # Europe's smaller ones (the Saône, the Somme), named in many languages
# North America's and Australia's (the Milk, the Cimarron, the Murrumbidgee, the Darling's
# tributaries: none in the world's), each river of a name the world's lack; North America's
# only from REGIONAL_LEAST km long (it has every fork: "Elm Fk. Trinity")
RIVERS_NORTH_AMERICA = "ne_10m_rivers_north_america.geojson"
RIVERS_AUSTRALIA = "ne_10m_rivers_australia.geojson"
RELIEFS = "ne_10m_geography_regions_polys.geojson"  # mountains, deserts, plains, peninsulas…
ELEVATIONS = "ne_10m_geography_regions_elevation_points.geojson"  # the peaks: reliefs at a point
WATERS = "ne_10m_geography_marine_polys.geojson"  # oceans, seas, gulfs, straits: French and English names
LAKES = "ne_50m_lakes.geojson"
# The reservoirs and lakes the 1:50m leaves out (the Volga's, the Tagus's): a river's Lake
# Centerline drawn where no lake is, so a lake it crosses is drawn, or its line runs on
LAKES_10M = "ne_10m_lakes.geojson"
REGIONS = "ne_10m_admin_1_states_provinces.geojson"  # each country's first-level divisions


# The build's steps (atlas_cache: each kept, by what it reads and its code): what build() did
# in one go, cut where a part of the atlas can change alone (a list of names, a threshold, a
# year's states), each step given what it reads, its result what the next ones read


def _world(countries: dict, places: dict, usual: dict, past: list, lakes: dict, capitals: dict) -> dict:
    """atlas.cbor's countries (Natural Earth's alone), cities, lakes and years."""
    return atlas(countries, places, usual, past, capitals) | {
        "lakes": lake_rings(lakes),
        "years": [[year, start, end] for year, (_, start, end) in LAYERS.items()],
    }


def _areas(countries: dict, world: dict, usual: dict) -> list[dict]:
    return areas(countries, world["countries"], usual)


def _territories(admin1: dict, world: dict, usual: dict, relief: dict) -> dict:
    return territories(admin1, world["countries"], usual, relief)


def _small_lands(admin1: dict, countries: dict, world: dict, usual: dict) -> dict:
    return small_lands(admin1, countries, world["countries"], usual)


def _coarse(world: dict) -> dict:
    """coarsen of a world's or a layer's countries."""
    return coarsen(world["countries"])


def _arced(regions_found: dict) -> dict:
    """arced_regions of every country's regions, by code."""
    return {code: arced_regions(data) for code, data in sorted(regions_found.items())}


def _fine_outlines(fine: dict, whole: dict) -> dict:
    """fine_outlines of atlas.cbor's countries."""
    return fine_outlines(fine, whole["countries"])


def _fine_waters(fine: dict, lands: dict, whole: dict) -> dict:
    """fine_waters of atlas.cbor's countries."""
    return fine_waters(fine, lands, whole["countries"])


def _rivers_to_sea(found: list, countries_10m: dict, whole: dict, fine_lands: dict) -> list:
    """rivers_to_sea on atlas.cbor's countries and lakes, the fine outlines."""
    return rivers_to_sea(found, countries_10m, whole["countries"], fine_lands, whole["lakes"])


def _whole_world(world: dict, areas_found: list, found_territories: dict, small: dict, admin1: dict) -> dict:
    """atlas.cbor: Natural Earth's countries, their far parts and small lands (outlined from the
    1:10m regions, refine_small), the world's parts."""
    world["areas"] = areas_found
    world["countries"] |= found_territories | small
    refine_small(world["countries"], admin1)
    return world


def _land_rings(world: dict, coarse: dict | None = None) -> list:
    """The countries' rings a map draws its land with: each country's own (atlas.cbor's), or its
    coarse outline (`coarse`, a wide frame's), a far part its own as ever."""
    countries = world["countries"]
    return [ring for code, c in countries.items() for ring in (coarse or {}).get(code, c.get("r", []))]


def _elevation(dem, land: list, glaciers: dict, shelves: dict, level: str, gdal: str) -> dict:
    """elevation/<level>.cbor (tools/atlas_elevation.py); `gdal`, the versions reading the
    model (rasterio's, GDAL's): a step made again when they change."""
    return elevation_level(dem, land, glaciers, shelves, level)


def _fine_ice(glaciers: dict, shelves: dict) -> object:
    """The fine level's ice (tools/atlas_elevation.py's fine_ice), made once for its bands."""
    return fine_ice(glaciers, shelves)


def _elevation_fine(dem, land: list, ice, band: int, gdal: str) -> dict:
    """A band of the fine level's tiles (elevation/fine/<tile>.cbor: fine_band's); `gdal` as
    _elevation's."""
    return fine_band(dem, land, ice, band)


def _asked_states(ever: dict, years: tuple[int, ...]) -> dict[int, str]:
    """The states OHM is asked for on the day of each of the layers `years`, by their ids."""
    return {year: ",".join(str(r["id"]) for r in ever["elements"] if on(r["tags"], LAYERS[year][0])) for year in years}


def _said_of(layer: dict) -> dict:
    """A layer's states without their outlines: their ids and tags. What the steps reading every
    layer at once are given: whole, a layer takes some 600 MB, the 22 more than CI's machine has."""
    return {"elements": [{k: v for k, v in r.items() if k in ("type", "id", "tags")} for r in layer["elements"]]}


def _credits(known: dict, *data: dict, ways: int) -> list[tuple[str, str]]:
    """What the layers' data owes (`ohm_credits`): `data`, the ways' tags of each day OHM is read
    at (the first `ways`), then the layers' states."""
    return ohm_credits({"elements": [w for d in data[:ways] for w in d["elements"]]}, known, *data[ways:])


def _state_items(fills: dict, *layers: dict) -> set[str]:
    """The Wikidata items of the states the layers draw, and FILLS_FILE's."""
    states = [ohm_tags(r) for data in layers for r in data["elements"]]
    found = {tags["wikidata"] for tags in states if "wikidata" in tags}
    return found | {fill["item"] for listed in fills.values() for fill in listed if "item" in fill}


def _state_articles() -> set[str]:
    """The Wikipedia articles ITEMS gives a state instead of its item's."""
    return {article for until, article in ITEMS.values()}


def _nations(countries: dict, world: dict) -> tuple[dict, list]:
    """Today's countries' names, by their keys and Wikidata items (a state of the past named as
    one of them: « France »; OHM's Italy of 1960 is Q38, Natural Earth's Italy), and their land."""
    today = {key: country["n"] for country in world["countries"].values() for key in country["k"]}
    today |= {
        f["properties"]["WIKIDATAID"]: world["countries"][f["properties"]["ADM0_A3"]]["n"]
        for f in countries["features"]
        if f["properties"].get("WIKIDATAID") and f["properties"]["ADM0_A3"] in world["countries"]
    }
    nations = [
        (world["countries"][code]["n"], shapely.make_valid(shape(f["geometry"])))
        for f in countries["features"]
        if (code := f["properties"]["ADM0_A3"]) != "ATA" and code in world["countries"]
    ]
    return today, nations


def _past_found(data: dict, named: dict, nations: tuple[dict, list], year: int) -> list:
    today, lands = nations
    return past_found(year, data, named, today, lands)


def _past_filled(states: list, named: dict, nations: tuple[dict, list], pieces: dict, fills: list, year: int) -> list:
    today, lands = nations
    return past_filled(year, states, named, today, lands, fills, pieces)


def _past_written(states: list, nations: tuple[dict, list], year: int) -> dict:
    return past_written(year, states, nations[1])


def _berlin(data: dict, admin1: dict, year: int) -> dict:
    """The two Berlins' rings on a layer's day (`berlin_rings`)."""
    return berlin_rings(data, admin1, LAYERS[year][0])


def past_fills() -> dict[str, list]:
    """FILLS_FILE: each layer's states OHM lacks."""
    fills = json.loads(FILLS_FILE.read_text(encoding="utf-8"))
    for year in fills:
        if int(year) not in LAYERS:
            raise ValueError(f"{FILLS_FILE.name}: {year} is no layer (LAYERS)")
    return fills


def _fill_pieces(countries: dict, admin1: dict, fills: dict) -> dict:
    """The land FILLS_FILE's states are made of, by its codes: today's countries (ADM0_A3) and
    first-level divisions (ISO 3166-2), Natural Earth's."""
    wanted = {code for listed in fills.values() for fill in listed for code in fill["land"]}
    found = {}
    for f in countries["features"]:
        if (code := f["properties"]["ADM0_A3"]) in wanted:
            found[code] = shapely.make_valid(shape(f["geometry"]))
    for f in admin1["features"]:
        if (code := f["properties"].get("iso_3166_2")) in wanted:
            found[code] = shapely.make_valid(shape(f["geometry"]))
    missing = sorted(wanted - set(found))
    if missing:
        raise ValueError(f"{FILLS_FILE.name}: no country nor division of Natural Earth coded {', '.join(missing)}")
    return found


def _own_nations(lands: dict, known: dict) -> dict:
    """Each country's nations: their regions, and their names (by English name, else itself)."""
    return {
        code: {"lands": parts_, "names": {n: known.get(f"{code}:{n}", {}) for n in parts_}}
        for code, parts_ in lands.items()
    }


def _names(all_regions: dict, world: dict, *states: dict) -> dict:
    """What a name the map refuses is, read only then (said in the refusal): the countries
    whose regions bear it, the years whose states do."""
    region_keys: dict = defaultdict(set)
    for code, data in all_regions.items():
        if code not in world["countries"]:
            continue
        for r in data["units"] + data["groups"]:
            for key in r["k"]:
                region_keys[key].add(code)
    state_names: dict = defaultdict(set)
    for data in states:
        for state in data["countries"].values():
            for key in state["k"]:
                state_names[key].add(data["year"])
    return {
        "regions": {k: sorted(v) for k, v in sorted(region_keys.items())},
        "states": {k: sorted(v) for k, v in sorted(state_names.items())},
    }


def _past_stages(
    cache: Cache, year: int, ohm: Node, named: Node, nations: Step, pieces: Step, fills: Node
) -> tuple[Step, ...]:
    """A year's three steps, `past_states`' stages: a change to the writing, the end most often
    changed, makes only it again."""
    found = cache.step(_past_found, ohm, named, nations, year=year, name=f"found {year}")
    year_fills = cache.value(f"fills {year}", fills.get().get(str(year), []))
    filled = cache.step(_past_filled, found, named, nations, pieces, year_fills, year=year, name=f"filled {year}")
    return found, filled, cache.step(_past_written, filled, nations, year=year, name=f"states {year}")


def _past_layers(
    cache: Cache,
    source: Callable[..., Node],
    folder: Path | None,
    refresh_history: bool,
    nations: Step,
    held_countries: Step,
    held_admin1: Node,
) -> dict[int, tuple[Step, ...]]:
    """Each layer's states (its year's stages): OHM's, and FILLS_FILE's for the land it leaves
    to none (`held_countries`, `held_admin1`: Natural Earth's as it gives them)."""
    ever_query = 'rel["boundary"="administrative"]["admin_level"="2"];out tags;'

    def named_on(date: str) -> str:  # (a folder given keeps its sources by their names)
        return "" if date == OHM_DATE else f"-{date[:10]}"

    # (OHM's states read once per day its database is read at: OHM_DATE, a later layer's own)
    dates = {year: OHM_DATES.get(year, OHM_DATE) for year in LAYERS}
    evers = {
        date: source(f"ohm-states{named_on(date)}.json", query=ever_query, date=date)
        for date in dict.fromkeys(dates.values())
    }
    asked = {
        date: cache.step(_asked_states, ever, years=tuple(y for y in LAYERS if dates[y] == date), name=f"asked {date}")
        for date, ever in evers.items()
    }

    def layer(year: int) -> Node:
        name = f"ohm-{year}.json"
        return source(name, query=f"rel(id:{asked[dates[year]].get()[year]});out geom;", date=dates[year])

    with ThreadPoolExecutor(max_workers=2) as pool:
        ohm = dict(zip(LAYERS, pool.map(layer, LAYERS), strict=True))
    # (read one at a time, their outlines left out, for the steps reading them all)
    said = [cache.step(_said_of, data, name=f"said of {year}") for year, data in ohm.items()]
    # (their licences: each state's, each of its ways' (asked apart: their tags), credited)
    licensed = [
        source(f"ohm-ways-licensed{named_on(date)}.json", query=ohm_ways_licensed_query(of.get()), date=date)
        for date, of in asked.items()
    ]
    known = cache.value("ohm licences", ohm_licences())
    check_ohm_credited(cache.step(_credits, known, *licensed, *said, ways=len(licensed)).get())
    fills = cache.value("fills", past_fills())
    pieces = cache.step(_fill_pieces, held_countries, held_admin1, fills)
    ids = cache.step(_state_items, fills, *said)
    titles = cache.step(_state_articles)
    named = cache.value("named", wikidata_items(folder, refresh_history, ids.get(), titles.get()))
    return {
        year: (
            *_past_stages(cache, year, ohm[year], named, nations, pieces, fills),
            cache.step(_berlin, ohm[year], held_admin1, year=year, name=f"Berlin {year}"),
        )
        for year in LAYERS
    }


def cache_folder() -> Path:
    """Where the steps are kept by default: the user's cache, outside git."""
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "notosaurus-atlas"


def build(
    folder: Path | None = None,
    refresh_history: bool = False,
    kept: Path | None = None,
    sources: Sources | None = None,
    present_only: bool = False,
) -> None:
    """The atlas's two archives, its steps read from `kept` when their code and data are the
    same (none: every step made), its sources kept by `sources` (else in `folder`, by name)."""
    sources = sources or Sources(folder)
    check_packages()
    import numpy

    cache = Cache(
        kept,
        salt=f"python {sys.version} shapely {shapely.__version__} geos {shapely.geos_version_string} "
        f"numpy {numpy.__version__}",
        root=ROOT,
    )

    def source(name: str, url: str | None = None, query: str | None = None, date: str = OHM_DATE) -> Node:
        """A source, by what it holds: kept by `sources` (read again for each step reading it),
        else downloaded (or asked: Overpass's `query`, on `date`), once, then kept."""
        pin = f"{OHM} {overpass_query(query, date)}" if query is not None else url or SOURCE + name
        path = sources.path(name, pin)
        # (an Overpass answer kept, by a build before this check or by hand: refused unless whole)
        read = overpass_checked if query is not None else json.loads
        if not (path and path.is_file()):
            ask = (lambda: overpass_whole(query, date)) if query is not None else lambda: fetch(name, None, url)
            raw = sources.get(name, pin, ask)
            if not (path and path.is_file()):
                return cache.source(name, lambda: read(raw), hashlib.sha256(raw).hexdigest())
        assert path is not None
        return cache.source(name, lambda: read(path.read_bytes()), cache.file_key(path))

    def relief_model() -> Node:
        """The elevation's relief model (ETOPO): kept by `sources` as any source, its value its
        path there (some 470 MB, read by the steps a part at a time), its bytes when kept
        nowhere; refused unless it is the one pinned, downloaded or kept."""
        path = sources.path(ETOPO, ETOPO_URL)
        if not (path and path.is_file()):
            raw = sources.get(ETOPO, ETOPO_URL, lambda: checked_etopo(fetch("", None, ETOPO_URL)))
            if not (path and path.is_file()):
                checked_etopo(raw)
                return cache.source(ETOPO, lambda: raw, ETOPO_SHA256)
        assert path is not None
        key = cache.file_key(path)
        if key != ETOPO_SHA256:
            raise ValueError(f"{path}: sha256 {key}, not the {ETOPO_SHA256} pinned (tools/atlas_elevation.py)")
        return cache.source(ETOPO, lambda: str(path), key)

    files = (COUNTRIES, PLACES, RIVERS, RIVERS_EUROPE, RELIEFS, WATERS, LAKES, LAKES_10M, REGIONS, CAPES)
    files += (RIVERS_NORTH_AMERICA, RIVERS_AUSTRALIA, COUNTRIES_10M, ELEVATIONS, GLACIERS, ICE_SHELVES)
    with ThreadPoolExecutor() as pool:  # all at once
        (countries_50m, places, main_rivers, europe, relief, marine, lakes_50m, lakes_10m, admin1, capes,
         north_america, australia, countries_10m, elevations, glaciers, shelves) = pool.map(source, files)  # fmt: skip
        dem = pool.submit(relief_model).result()
    # (the past's states OHM lacks made of Natural Earth's countries and divisions as it gives
    # them, FILLS_FILE's codes: never changed by RECOGNISED)
    held_countries = cache.step(finer_countries, countries_50m, countries_10m, name="held countries")
    held_admin1 = admin1
    # The lands the UN recognise to another country than their holder's given to that one
    disputed = source(DISPUTED)
    places = cache.step(recognised_places, places, disputed)
    admin1 = cache.step(recognised_regions, admin1, countries_10m, disputed)
    countries_50m = cache.step(recognised_countries, countries_50m, disputed, name="recognised countries 50m")
    countries_10m = cache.step(recognised_countries, countries_10m, disputed)
    countries = cache.step(finer_countries, countries_50m, countries_10m)
    # (the reservoirs' years: Natural Earth's, else Wikidata's, kept in RESERVOIRS_FILE)
    reservoirs = cache.value(
        "reservoirs", reservoir_facts(reservoir_items(lakes_50m.get(), lakes_10m.get()), refresh_history)
    )
    lakes = cache.step(drawn_lakes, lakes_50m, lakes_10m, reservoirs)
    usual = cache.value("usual", usual_names(sources))
    # (the capitals Wikidata gives, kept in CAPITALS_FILE)
    capitals = cache.value("capitals", capital_items(countries_50m.get(), refresh_history))
    world = cache.step(
        _world, countries, places, usual, cache.value("history", history(folder, refresh_history)), lakes, capitals
    )
    found_territories = cache.step(_territories, admin1, world, usual, relief)
    small = cache.step(_small_lands, admin1, countries, world, usual)
    whole = cache.step(
        _whole_world, world, cache.step(_areas, countries, world, usual), found_territories, small, admin1
    )
    # The borders of past years: OHM's states of each layer's day (two layers asked at once:
    # Overpass serves two queries at a time), FILLS_FILE's for the land OHM leaves to none
    nations = cache.step(_nations, countries, world)
    # (the peaks' and the listed landforms' names and points, whether a peak is a volcano:
    # Wikidata's, kept in POINTS_FILE)
    points = cache.value("relief points", relief_points(point_items(elevations.get()), refresh_history))
    all_reliefs = cache.step(reliefs, relief, elevations, points)
    all_waters = cache.step(waters, marine, lakes, cache.value("passages", passages(folder, refresh_history)))
    codes = cache.step(region_codes, admin1)
    # A country's nations (the UK's four, Belgium's regions): its regions grouped, their names in
    # the page's languages
    lands = cache.step(country_nations, admin1)
    own_nations = cache.step(
        _own_nations, lands, cache.value("nation names", nation_names(lands.get(), refresh_history))
    )
    all_regions = cache.step(
        regions, admin1, cache.value("region names", region_names(codes.get(), refresh_history)), own_nations
    )
    # A regional map's outlines (fine/<code>.cbor): the countries simplified together again,
    # finer, and each country's regions
    fine_countries = cache.step(
        finer_countries, countries_50m, countries_10m, tolerance=FINE_TOLERANCE, name="fine countries"
    )
    fine_lands = cache.step(_fine_outlines, fine_countries, whole)
    fine_closed = cache.step(_fine_waters, fine_countries, fine_lands, whole)
    fine_divisions = cache.step(fine_regions, admin1, own_nations)

    # (today's package alone, `present_only`: the past's states and the history package not
    # made, the build's longest steps; a release builds both)
    layers = (
        {}
        if present_only
        else _past_layers(cache, source, folder, refresh_history, nations, held_countries, held_admin1)
    )
    # (the past's years, each read by none of the others and the build's longest steps, three
    # quarters of a cold build: made side by side, some gigabyte each, the oldest (longest) first,
    # a year's next stage as soon as the one before is made)
    cache.make_all([step for steps in layers.values() for step in steps], workers=min(4, os.process_cpu_count() or 1))
    states = {year: steps[-2] for year, steps in layers.items()}
    # (as shipped: with their parts, the two Berlins and France's zones, which no sea way nor
    # coarse outline reads)
    shipped_states = {
        year: cache.step(with_berlin, states[year], steps[-1], name=f"with Berlin {year}")
        for year, steps in layers.items()
    }
    if shipped_states:
        demarcation = source(DEMARCATION, url=DEMARCATION_URL)
        shipped_states[ZONES_LAYER] = cache.step(
            with_zones, shipped_states[ZONES_LAYER], demarcation, name="with France's zones"
        )
    # (the rivers' names in the page's languages they lack: Wikidata's, kept in RIVERS_FILE)
    found_rivers = cache.step(
        rivers, main_rivers, cache.step(regional_rivers, europe, north_america, australia, main_rivers), lakes
    )
    named_rivers = cache.step(
        _named_rivers, found_rivers, cache.value("river names", river_labels(found_rivers.get(), refresh_history))
    )
    # (each end Natural Earth puts at its sea and a map inland drawn on to the water it draws)
    to_sea = cache.step(_rivers_to_sea, named_rivers, countries_10m, whole, fine_lands)
    by_file = {
        "atlas.cbor": whole,
        "rivers.cbor": to_sea,
        "reliefs.cbor": all_reliefs,
        "waters.cbor": all_waters,
        "ways.cbor": cache.step(seaways, whole, all_waters, all_reliefs, capes, *states.values()),
    }
    # (coarse outlines and regions' arcs as steps of their own: a warm build reads them back)
    coarse = cache.step(_coarse, whole, name="coarse")
    past_coarse = {year: cache.step(_coarse, state, name=f"coarse {year}") for year, state in states.items()}
    arcs = cache.step(_arced, all_regions)
    # The elevation's levels (elevation/<level>.cbor), each within the land its maps draw: a wide
    # frame's coarse outlines, else the countries' own; made side by side (a gigabyte or two each)
    import rasterio

    gdal = f"rasterio {rasterio.__version__} gdal {rasterio.__gdal_version__}"
    lands = {
        "coarse": cache.step(_land_rings, whole, coarse, name="coarse land"),
        "normal": cache.step(_land_rings, whole, name="land"),
        "fine": cache.step(_land_rings, whole, fine_lands, name="fine land"),
    }
    elevation = {
        level: cache.step(
            _elevation, dem, lands["coarse" if level == "coarse" else "normal"], glaciers, shelves,
            level=level, gdal=gdal, name=f"elevation {level}",
        )
        for level in LEVELS
    }  # fmt: skip
    # (and a regional map's, the fine level: its tiles made a band at a time, within the land drawn
    # with the countries' fine outlines)
    ice = cache.step(_fine_ice, glaciers, shelves, name="fine ice")
    fine = [
        cache.step(_elevation_fine, dem, lands["fine"], ice, band=band, gdal=gdal, name=f"elevation fine {band}")
        for band in range(fine_bands())
    ]
    steps = [*elevation.values(), *fine]
    cache.make_all(steps, workers=min(len(steps), os.process_cpu_count() or 1))
    names = cache.step(_names, all_regions, whole, *shipped_states.values()).get()
    ways = by_file["ways.cbor"].get()  # (read once: some 2.5 MB unpickled)
    world_data = whole.get()
    kinds = {name: step.get() for name, step in by_file.items() if name not in ("atlas.cbor", "ways.cbor")}
    present = present_files(
        world_data,
        ways,
        kinds,
        fine_lands.get(),
        fine_closed.get(),
        fine_divisions.get(),
        arcs.get(),
        coarse.get(),
        names,
        {level: step.get() for level, step in elevation.items()} | {"fine": [step.get() for step in fine]},
    )
    states_data = {year: step.get() for year, step in shipped_states.items()}
    past_coarse_data = {year: step.get() for year, step in past_coarse.items()}
    past = past_files(world_data, names, states_data, past_coarse_data, ways.get("past", {}))
    write_archives(((PRESENT, present), (PAST, past))[: 1 if present_only else 2])
    # (each step made with its own time: where a build's time goes)
    made = ", ".join(f"{name} {cache.seconds.get(name, 0):.0f} s" for name in cache.made)
    print(f"Steps made: {made or 'none'}; kept: {len(cache.kept)}")
    # (what it read, for the sources' release: tools/atlas_sources.py publish)
    sources.write_used(TARGET / "sources.json")


if __name__ == "__main__":
    flags = {"--refresh-history", "--no-cache", "--no-sources-cache", "--present-only"}
    arguments = [a for a in sys.argv[1:] if a not in flags and not a.startswith("--cache=")]
    chosen = [a.removeprefix("--cache=") for a in sys.argv[1:] if a.startswith("--cache=")]
    started = time.monotonic()
    given = Path(arguments[0]) if arguments else None
    build(
        given,
        "--refresh-history" in sys.argv[1:],
        None if "--no-cache" in sys.argv[1:] else Path(chosen[-1]) if chosen else cache_folder(),
        sources_for(given, "--no-sources-cache" in sys.argv[1:]),
        "--present-only" in sys.argv[1:],
    )
    print(f"{time.monotonic() - started:.0f} s")
