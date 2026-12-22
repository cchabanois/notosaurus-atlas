"""Today's countries (tools/atlas.py: atlas.cbor, regions/<code>.cbor): Natural Earth's, a land
the United Nations recognise to another country than its holder's given to that one, their
cities and capitals, their first-level divisions and nations, their far parts and small lands,
the world's parts."""

import json
import math
import re
import sys
import urllib.parse
from collections import defaultdict

import shapely
from atlas_archives import ROOT
from atlas_download import WIKIDATA_SPARQL, download, written
from atlas_names import CLDR_LANGUAGES, LETTERS, fold, in_languages, named, names, tagged, usual_in_languages
from atlas_shapes import (
    DETAIL,
    FINE_TOLERANCE,
    NEAR,
    SCALE,
    TOLERANCE,
    area,
    area_of,
    box,
    extent,
    finer_enclaves,
    ints,
    main_rings,
    on_grid,
    on_side,
    one_side,
    outline,
    parts,
    polygonal,
    simplified_together,
    tolerance,
)
from shapely.geometry import shape

SHARE_HELD = 0.25  # a 1:10m unit 1:50m lacks goes to the country holding this much of it there
# Natural Earth draws who holds a land; a lesson, who the United Nations recognise it to. Its
# disputed areas (DISPUTED, each by its BRK_A3) the UN recognise to another country than their
# holder's given to that one (recognised_*): its land, its towns, its regions (`region`: the
# one of the country's it joins, None: the holder's regions in it become the country's)
DISPUTED = "ne_10m_admin_0_disputed_areas.geojson"
RECOGNISED = (
    # Crimea and Sevastopol, Ukraine's (General Assembly resolution 68/262, 2014)
    {"area": "B89", "holder": "RUS", "country": "UKR", "region": None},
    # Western Sahara, a non-self-governing territory (the UN's list), Morocco's side of the berm too
    {"area": "B19", "holder": "MAR", "country": "SAH", "region": "EH-X01~"},
    # the Golan Heights, Syria's (Security Council resolution 497, 1981)
    {"area": "B16", "holder": "ISR", "country": "SYR", "region": "SY-QU"},
    # East Jerusalem, occupied Palestinian territory (Security Council resolutions 478, 1980, and 2334, 2016)
    {"area": "B98", "holder": "ISR", "country": "PSX", "region": "PS-WBK"},
)
RECOGNISED_WITHIN = 0.9  # a holder's region this much within a disputed area is that area's
# Cities Natural Earth has under their name of today, by their country and that name (folded):
# their former names, in the page's languages (Leningrad, Saïgon, Bombay, Pékin)
OLD_NAMES = {
    ("RUS", "st petersburg"): (
        "Petrograd",
        "Pétrograd",
        "Pietrogrado",
        "Petrogrado",
        "Leningrad",
        "Léningrad",
        "Leningrado",
    ),
    ("RUS", "volgograd"): ("Stalingrad", "Stalingrado", "Tsaritsyne", "Tsaritsyn", "Zarizyn"),
    ("VNM", "ho chi minh city"): ("Saïgon", "Saigon", "Saigón"),
    ("IND", "mumbai"): ("Bombay", "Bombaim"),
    ("IND", "chennai"): ("Madras",),
    ("IND", "kolkata"): ("Calcutta", "Calcutá", "Kalkutta"),
    ("CHN", "beijing"): ("Pékin", "Peking", "Pequim", "Pechino", "Pekín"),
    ("CHN", "guangzhou"): ("Canton", "Kanton", "Cantão", "Cantón"),
    ("CHN", "nanjing"): ("Nankin", "Nanking", "Nanquim", "Nanchino"),
    ("COD", "kinshasa"): ("Léopoldville", "Leopoldville"),
    ("ZWE", "harare"): ("Salisbury",),
    ("MMR", "yangon"): ("Rangoun", "Rangoon", "Rangun"),
    ("POL", "gdansk"): ("Dantzig", "Danzig", "Dánzig", "Danzica"),
    ("POL", "wroclaw"): ("Breslau", "Breslavia"),
    ("RUS", "kaliningrad"): ("Königsberg", "Kœnigsberg", "Konigsberg"),
    ("SVK", "bratislava"): ("Presbourg", "Pressburg", "Presburgo"),
    ("UKR", "lviv"): ("Lemberg", "Lwów", "Lvov", "Léopol"),
    ("UKR", "kyiv"): ("Kiev", "Kiew", "Kíev"),
    ("KAZ", "almaty"): ("Alma-Ata",),
    ("MOZ", "maputo"): ("Lourenço Marques",),
}


def _disputed_areas(disputed: dict) -> dict:
    """RECOGNISED's areas, by their BRK_A3 (Natural Earth's DISPUTED); one it lacks stops the build."""
    found = {
        p["BRK_A3"]: shapely.make_valid(shape(f["geometry"]))
        for f in disputed["features"]
        if (p := f["properties"])["BRK_A3"] in {r["area"] for r in RECOGNISED} and f["geometry"]
    }
    missing = sorted({r["area"] for r in RECOGNISED} - set(found))
    if missing:
        raise ValueError(f"{DISPUTED}: no disputed area {', '.join(missing)} (RECOGNISED)")
    return found


def _as_geojson(geometry) -> dict:
    return json.loads(shapely.to_geojson(geometry))


def recognised_countries(countries: dict, disputed: dict) -> dict:
    """The countries (Natural Earth's, any scale), each of RECOGNISED's areas taken from its
    holder's land and given to the country the UN recognise it to."""
    areas = _disputed_areas(disputed)
    features = [dict(f, properties=dict(f["properties"])) for f in countries["features"]]
    for rule in RECOGNISED:
        area = areas[rule["area"]]
        held = [f for f in features if f["properties"]["ADM0_A3"] == rule["holder"] and f["geometry"]]
        to = [f for f in features if f["properties"]["ADM0_A3"] == rule["country"] and f["geometry"]]
        if not held or not to:
            raise ValueError(f"RECOGNISED {rule['area']}: no {rule['holder']} or {rule['country']} in the countries")
        land = []
        for f in held:
            g = shapely.make_valid(shape(f["geometry"]))
            land.append(g.intersection(area))
            f["geometry"] = _as_geojson(polygonal(shapely.make_valid(g.difference(area))))
        given = shapely.union_all([shapely.make_valid(shape(to[0]["geometry"])), *land])
        to[0]["geometry"] = _as_geojson(polygonal(shapely.make_valid(given)))
    return {**countries, "features": features}


def recognised_regions(admin1: dict, countries: dict, disputed: dict) -> dict:
    """The first-level divisions as RECOGNISED's areas go (`countries`: Natural Earth's 1:10m,
    as their holders hold them): a holder's region lying in an area its new country's (its
    codes that country's: Crimea's, Sevastopol's), or, when the rule names a region of that
    country, the area's land joined to that one (the Golan to Quneitra) and the holder's
    regions in it left out (Morocco's in Western Sahara); a holder's region partly in it
    without that part."""
    areas = _disputed_areas(disputed)
    features = [dict(f, properties=dict(f["properties"])) for f in admin1["features"] if f["geometry"]]
    codes = ("adm0_a3", "admin", "geonunit", "gu_a3", "sov_a3")
    for rule in RECOGNISED:
        area = areas[rule["area"]]
        holder_land = shapely.union_all(
            [shape(f["geometry"]) for f in countries["features"] if f["properties"]["ADM0_A3"] == rule["holder"]]
        )
        land = shapely.make_valid(holder_land).intersection(area)
        own = next(f for f in features if f["properties"]["adm0_a3"] == rule["country"])
        kept = []
        for f in features:
            p = f["properties"]
            if p["adm0_a3"] != rule["holder"]:
                kept.append(f)
                continue
            g = shapely.make_valid(shape(f["geometry"]))
            inside = g.intersection(area).area
            if inside >= RECOGNISED_WITHIN * g.area:
                if rule["region"] is None:
                    p.update({c: own["properties"][c] for c in codes})
                    kept.append(f)
                continue  # (its land the named region's)
            if inside > 0:
                f["geometry"] = _as_geojson(polygonal(shapely.make_valid(g.difference(area))))
            kept.append(f)
        if rule["region"] is not None:
            (joined,) = [f for f in kept if f["properties"]["iso_3166_2"] == rule["region"]]
            given = shapely.union_all([shapely.make_valid(shape(joined["geometry"])), land])
            joined["geometry"] = _as_geojson(polygonal(shapely.make_valid(given)))
        features = kept
    return {**admin1, "features": features}


def recognised_places(places: dict, disputed: dict) -> dict:
    """The towns in RECOGNISED's areas their new country's (Simferopol Ukraine's, Laâyoune
    Western Sahara's), its codes as Natural Earth gives that country's own towns."""
    areas = _disputed_areas(disputed)
    features = [dict(f, properties=dict(f["properties"])) for f in places["features"]]
    for rule in RECOGNISED:
        area = areas[rule["area"]]
        own = next((f["properties"] for f in features if f["properties"]["ADM0_A3"] == rule["country"]), None)
        for f in features:
            p = f["properties"]
            if p["ADM0_A3"] == rule["holder"] and area.contains(shape(f["geometry"])):
                if own is None:
                    raise ValueError(f"RECOGNISED {rule['area']}: no town of {rule['country']} to take its codes from")
                p.update({c: own[c] for c in ("ADM0_A3", "SOV_A3", "ADM0NAME", "SOV0NAME", "ISO_A2") if c in own})
    return {**places, "features": features}


def finer_countries(coarse: dict, fine: dict, tolerance: float = TOLERANCE) -> dict:
    """The countries the atlas has, 1:50m's (`coarse`: which, their names, codes and properties),
    on 1:10m's shapes (`fine`), the scale of the regions, lakes and rivers drawn with them: a
    border one line with a region's, a coast as the regions draw it. A unit 1:10m alone cuts out
    (a lease, a land no one claims, a base area: Baikonur, Guantánamo, Bir Tawil, Akrotiri) goes
    to the country holding it at 1:50m (SHARE_HELD of it at least), the country whole as ever; one
    no country holds there (a reef, an islet at sea) is left out, as 1:50m leaves it."""
    held = {f["properties"]["ADM0_A3"]: f for f in coarse["features"]}
    coarse_shapes = {code: shapely.make_valid(shape(f["geometry"])) for code, f in held.items() if f["geometry"]}
    shapes: dict = defaultdict(list)
    for f in fine["features"]:
        if not f["geometry"]:
            continue
        code, g = f["properties"]["ADM0_A3"], shapely.make_valid(shape(f["geometry"]))
        if code not in held:
            share = {c: g.intersection(s).area / g.area for c, s in coarse_shapes.items() if g.area and s.intersects(g)}
            code = max(share, key=share.get, default=None)
            if code is None or share[code] < SHARE_HELD:
                continue
        shapes[code].append(g)
    codes = [code for code in held if shapes.get(code)]
    whole = [shapely.union_all(shapes[code]) for code in codes]
    simple = finer_enclaves(whole, simplified_together(whole, tolerance))
    finer = dict(zip(codes, simple, strict=True))
    features = []
    for code, f in held.items():
        geometry = json.loads(shapely.to_geojson(finer[code])) if code in finer and not finer[code].is_empty else None
        # (a country the simplification leaves no ring of, the Vatican, Tuvalu: 1:50m's shape, as
        # ever)
        if geometry and outline(geometry, simplified_already=True):
            f = {**f, "geometry": geometry, "properties": {**f["properties"], "_simplified": True}}
        features.append(f)
    return {**coarse, "features": features}


def two_letters(properties: dict) -> str:
    """A country's two-letter code (ISO 3166-1), Natural Earth's own when it gives none."""
    code = properties.get("ISO_A2")
    return properties.get("ISO_A2_EH") or "" if code in (None, "-99") else code


def atlas(
    countries: dict, places: dict, usual: dict | None = None, past: list | None = None, capital_of: dict | None = None
) -> dict:
    """The countries, their cities (`capital_of`: Wikidata's, capital_items'; else Natural Earth's)
    and the places of history (`past`)."""
    out_countries, codes = {}, {}
    for feature in countries["features"]:
        p = feature["properties"]
        code = p["ADM0_A3"]
        rings = outline(feature["geometry"], simplified_already=feature["properties"].get("_simplified", False))
        if not rings:
            continue
        all_names = names(p, p["NAME"])
        out_countries[code] = {
            "n": all_names,
            # (its ISO code too where Natural Earth's own differs: South Sudan SDS, SSD)
            "k": sorted(
                {fold(n) for n in all_names}
                | {code.lower()}
                | ({p["ISO_A3"].lower()} if p.get("ISO_A3") not in (None, "-99") else set())
            ),
            "b": box(rings),
            "f": box(main_rings(rings)),
            "r": rings,
        }
        codes[code] = True
    # A dependency's holder (Greenland's, Bermuda's, French Polynesia's): "o", its code
    sovereigns = {
        p["SOVEREIGNT"]: p["ADM0_A3"]
        for f in countries["features"]
        if (p := f["properties"])["ADMIN"] == p["SOVEREIGNT"]
    }
    for feature in countries["features"]:
        p = feature["properties"]
        holder = sovereigns.get(p["SOVEREIGNT"])
        if (
            p["ADM0_A3"] in out_countries
            and holder in out_countries
            and holder != p["ADM0_A3"]
            and p["TYPE"] != "Indeterminate"
        ):
            out_countries[p["ADM0_A3"]]["o"] = holder
    # The usual names (CLDR) of a two-letter code only one country has (the Australian
    # territories have Australia's), and never a name another country already goes by
    holders: dict[str, list[str]] = defaultdict(list)
    for feature in countries["features"]:
        if feature["properties"]["ADM0_A3"] in out_countries:
            holders[two_letters(feature["properties"])].append(feature["properties"]["ADM0_A3"])
    taken = defaultdict(set)
    for code, country in out_countries.items():
        for key in country["k"]:
            taken[key].add(code)
    # (each two-letter code its country's before any usual name: the United Kingdom's short
    # name in Spanish, « RU », is Russia's code)
    for two, held in holders.items():
        if two.isalpha() and len(held) == 1:
            taken[fold(two)].add(held[0])
    added: dict[str, set[str]] = defaultdict(set)
    for two, held in holders.items():
        if two and len(held) == 1:
            for name in (usual or {}).get(two, []):
                if not taken[fold(name)] - {held[0]}:
                    added[fold(name)].add(held[0])
    for key, held in added.items():
        if len(held) == 1:
            (code,) = held
            out_countries[code]["k"] = sorted(set(out_countries[code]["k"]) | {key})
    # Its name in each of the page's languages (CLDR's usual one, else Natural Earth's), and its
    # two-letter code (ISO 3166-1 alpha-2) when it alone has it and no other goes by it
    own_properties = {f["properties"]["ADM0_A3"]: f["properties"] for f in countries["features"]}
    for code, country in out_countries.items():
        two = two_letters(own_properties[code])
        single = bool(two) and holders.get(two) == [code]
        cldr = usual_in_languages(usual or {}, two) if single else {}
        cldr = {lang: n for lang, n in cldr.items() if not taken[fold(n)] - {code}}
        tagged(country, cldr, in_languages(own_properties[code]))
        if single and two.isalpha() and not taken[fold(two)] - {code}:
            country["k"] = sorted(set(country["k"]) | {fold(two)})
    by_country: dict[str, list] = {}
    # (a country Natural Earth codes otherwise than ISO, its towns by ISO's: South Sudan SDS,
    # Juba's SSD)
    by_iso = {p.get("ISO_A3"): code for code, p in own_properties.items() if p.get("ISO_A3") not in (None, "-99")}
    for feature in places["features"]:
        p = feature["properties"]
        code = p["ADM0_A3"]
        code = code if code in codes else by_iso.get(code, code)
        # (a territory too small for the countries' scale, its towns its holder's: Gibraltar,
        # Longyearbyen; chosen among its own, as a country's)
        if code in codes or p.get("SOV_A3") in codes:
            by_country.setdefault(code, []).append(p | {"_xy": feature["geometry"]["coordinates"]})
    cities = []
    for own, found in sorted(by_country.items()):
        code = own if own in codes else found[0]["SOV_A3"]
        found.sort(key=lambda p: -(p.get("POP_MAX") or 0))
        # its capitals, Wikidata's when it gives some (capitals_of), Natural Earth's ADM0CAP else
        item = own_properties[code].get("WIKIDATAID") or "" if own == code else ""
        wikidata = capitals_of(code, item, found, capital_of or {}) if item else None
        if wikidata is not None:
            ids = {id(p) for p in wikidata}
            found = [p | {"ADM0CAP": 1 if id(p) in ids else 0} for p in found]
        # (a country none of whose towns Natural Earth marks its capital, South Sudan: the one it
        # classes so, Juba)
        if wikidata is None and not any(p.get("ADM0CAP") == 1 for p in found):
            found = [p | {"ADM0CAP": 1} if p.get("FEATURECLA") == "Admin-0 capital" else p for p in found]
        # Every town Natural Earth has (its 1:10m populated places): a lesson's town however small
        # (Inverness, Versailles, Calais), its capitals, its regions' and the largest among them
        chosen = found
        for p in chosen:
            x, y = p["_xy"]
            x = on_side(x, out_countries[code]["b"])  # (on its country's side of the 180th meridian)
            all_names = names(p, p["NAME"])
            # (a name of two, "Londonderry/Derry": each found too, the name written as it is)
            parts = {part.strip() for n in all_names if "/" in n for part in n.split("/") if part.strip()}
            # (its Wikidata item a key too: "Q90", a city never mistaken)
            item = [fold(p["WIKIDATAID"])] if re.fullmatch(r"Q\d+", p.get("WIKIDATAID") or "") else []
            city = {
                "c": code,
                "n": all_names,
                "k": sorted({fold(n) for n in all_names} | {fold(n) for n in parts} | set(item)),
                "x": round(x * SCALE),
                "y": round(y * SCALE),
                "p": p.get("POP_MAX") or 0,
                "cap": p.get("ADM0CAP") == 1,
            }
            cities.append(tagged(city, in_languages(p)))
    for city in cities:  # their former names (Leningrad, Saïgon)
        for key in city["k"]:
            for old in OLD_NAMES.get((city["c"], key), ()):
                city["k"] = sorted(set(city["k"]) | {fold(old)})
    for place in past or []:
        add_place(place, cities, countries)
    return {"scale": SCALE, "letters": LETTERS, "countries": out_countries, "cities": cities}


def add_place(place: dict, cities: list[dict], countries: dict) -> None:
    """A place of history: its names added to Natural Earth's city when it is the same (one of
    its names, within 0.3°), else a city of its own, in the country it lies in (or the nearest:
    a coast); preferred ("h") among places of the same name when no country tells them apart."""
    x, y = place["xy"]
    keys = {fold(n) for n in place["n"]}
    for city in cities:
        if (
            keys & set(city["k"])
            and abs(city["x"] - x * SCALE) <= 0.3 * SCALE
            and abs(city["y"] - y * SCALE) <= 0.3 * SCALE
        ):
            city["k"] = sorted(set(city["k"]) | keys)
            city["h"] = 1
            return
    point = shapely.Point(x, y)
    shapes = [(f["properties"]["ADM0_A3"], shape(f["geometry"])) for f in countries["features"]]
    code = min(shapes, key=lambda item: item[1].distance(point))[0]
    cities.append(
        tagged(
            {
                "c": code,
                "n": list(place["n"]),
                "k": sorted(keys),
                "x": round(x * SCALE),
                "y": round(y * SCALE),
                "p": 0,
                "cap": False,
                "h": 1,
            },
            place.get("l", {}),
        )
    )


REGIONS_FILE = ROOT / "tools" / "atlas-regions.json"  # what Wikidata gave for the regions' codes, kept


def iso_code(text: str | None) -> str:
    """An ISO 3166-2 code as Natural Earth writes it ("IT-25", "ES.AN"), as ISO does; "" else."""
    text = (text or "").strip().replace(".", "-")
    return text if re.fullmatch(r"[A-Z]{2}-[A-Z0-9]{1,3}", text) else ""


def region_codes(admin1: dict) -> list[str]:
    """The ISO codes of every region and group of regions Natural Earth has."""
    found = set()
    for f in admin1["features"]:
        p = f["properties"]
        found |= {iso_code(p.get("iso_3166_2")), iso_code(p.get("region_cod"))}
    return sorted(found - {""})


def region_names(codes: list[str], refresh: bool = False) -> dict[str, dict[str, str]]:
    """Each region's name in each of the page's languages from Wikidata (CC0), by its ISO code
    ("IT-75": fr Pouilles, en Apulia, de Apulien…), as REGIONS_FILE keeps them; the codes it
    lacks asked (all with `refresh`), then kept. `codes`: region_codes'."""
    kept = {} if refresh or not REGIONS_FILE.is_file() else json.loads(REGIONS_FILE.read_text(encoding="utf-8"))
    kept = {c: names for c, names in kept.items() if isinstance(names, dict)}  # (kept before by language: asked again)
    asked = [c for c in codes if c not in kept]
    for start in range(0, len(asked), 400):
        batch = asked[start : start + 400]
        query = (
            "SELECT ?code ?l WHERE { VALUES ?code {"
            + " ".join(f'"{c}"' for c in batch)
            + '} ?i wdt:P300 ?code. ?i rdfs:label ?l. FILTER(LANG(?l) IN ("fr","en","de","es","it","pt")) }'
        )
        url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
        found: dict = defaultdict(dict)
        for b in download(f"wikidata-regions-{start}.json", None, url)["results"]["bindings"]:
            found[b["code"]["value"]][b["l"]["xml:lang"]] = b["l"]["value"]
        for code in batch:
            kept[code] = {lang: found[code][lang] for lang in CLDR_LANGUAGES if lang in found[code]}
    kept = {c: kept[c] for c in codes}
    text = json.dumps(kept, ensure_ascii=False, separators=(",", ":"))[1:-1].replace('},"', '},\n"').join("{}")
    written(REGIONS_FILE, (text + "\n").encode())
    return kept


# What Wikidata gave for the countries' capitals, kept: Natural Earth's (ADM0CAP) is the seat
# of government where it differs (Dar es Salaam for Dodoma, Cotonou for Porto-Novo), and not
# kept up (Gitega since 2019)
CAPITALS_FILE = ROOT / "tools" / "atlas-capitals.json"
CAPITAL_NEAR = 0.1  # degrees: a capital no town of Natural Earth is, the town this near it


def capital_items(countries: dict, refresh: bool = False) -> dict[str, list[list]]:
    """Each country's capitals from Wikidata (CC0, its "capital", P36), by the country's item
    (Natural Earth's WIKIDATAID): [item, English label, longitude, latitude] each; its preferred ones, else its
    normal ones, never a deprecated one nor one that ended (Malabo, Abidjan); [] when it has
    none. As CAPITALS_FILE keeps them; the countries it lacks asked (all with `refresh`), then
    kept."""
    kept = {} if refresh or not CAPITALS_FILE.is_file() else json.loads(CAPITALS_FILE.read_text(encoding="utf-8"))
    given = [f["properties"].get("WIKIDATAID") or "" for f in countries["features"]]
    items = sorted({i for i in given if re.fullmatch(r"Q\d+", i)})
    missing = [i for i in items if i not in kept]
    if missing:
        query = (
            "SELECT ?c ?cap ?label ?at ?rank ?end WHERE { VALUES ?c { "
            + " ".join(f"wd:{i}" for i in missing)
            + " } ?c p:P36 ?s. ?s ps:P36 ?cap; wikibase:rank ?rank. OPTIONAL { ?s pq:P582 ?end }"
            ' OPTIONAL { ?cap rdfs:label ?label FILTER(LANG(?label) = "en") } OPTIONAL { ?cap wdt:P625 ?at } }'
        )
        url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
        ranked: dict[str, dict[str, list[list]]] = defaultdict(lambda: defaultdict(list))
        for b in download("wikidata-capitals.json", None, url)["results"]["bindings"]:
            rank = b["rank"]["value"].rsplit("#", 1)[1]
            if rank == "DeprecatedRank" or "end" in b:
                continue
            at = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", b.get("at", {}).get("value", ""))
            capital = [b["cap"]["value"].rsplit("/", 1)[1], b.get("label", {}).get("value", "")]
            capital += [round(float(at[1]), 4), round(float(at[2]), 4)] if at else []
            listed = ranked[b["c"]["value"].rsplit("/", 1)[1]][rank]
            if not any(c[0] == capital[0] for c in listed):  # (one point each: its first)
                listed.append(capital)
        for i in missing:
            found = ranked.get(i, {})
            kept[i] = sorted(found.get("PreferredRank") or found.get("NormalRank") or [])
    written(CAPITALS_FILE, (json.dumps(dict(sorted(kept.items())), ensure_ascii=False, indent=1) + "\n").encode())
    return kept


def capitals_of(code: str, item: str, found: list[dict], capitals: dict) -> list[dict] | None:
    """A country's capitals among its towns (`found`, Natural Earth's), as Wikidata gives them
    (`capitals`, capital_items'): each by its item, else by its English name, else the town
    within CAPITAL_NEAR of its point (Ngerulmud in Melekeok, Saipan's Capitol Hill); None when
    Wikidata gives it none (Natural Earth's then: ADM0CAP)."""
    wanted = capitals.get(item) or []
    if not wanted:
        return None
    chosen = []
    for capital in wanted:
        item_, label = capital[0], capital[1]
        by_item = [p for p in found if p.get("WIKIDATAID") == item_]
        named = lambda p: {fold(p.get("NAME") or ""), fold(p.get("NAME_EN") or "")}  # noqa: E731
        by_name = [p for p in found if label and fold(label) in named(p)]
        near = []
        if len(capital) == 4:
            far = lambda p, x=capital[2], y=capital[3]: math.hypot(p["_xy"][0] - x, p["_xy"][1] - y)  # noqa: E731
            near = sorted((p for p in found if far(p) <= CAPITAL_NEAR), key=far)
        chosen += by_item[:1] or by_name[:1] or near[:1]  # (one town each: the largest, Pyongyang is two)
    if not chosen:
        print(f"{code}'s capital ({', '.join(c[1] or c[0] for c in wanted)}): none of its towns", file=sys.stderr)
    return chosen


NATIONS_FILE = ROOT / "tools" / "atlas-nations.json"  # what Wikidata gave for the nations, kept
NATION_NEAR = 3  # degrees: a country's part this near its largest one is a nation of it (not a far part)


def country_nations(admin1: dict) -> dict[str, dict]:
    """The parts Natural Earth names a country's regions by (its "geonunit": the United
    Kingdom's England, Scotland, Wales and Northern Ireland, Belgium's Flanders and Wallonia;
    never one named as the country), when it has two or more near one another (not its far
    parts: France's Guadeloupe, Portugal's Azores): per country, each part's English name and
    its land."""
    by_country: dict = defaultdict(lambda: defaultdict(list))
    for f in admin1["features"]:
        p = f["properties"]
        if f["geometry"] and p.get("geonunit") and p["geonunit"] != p.get("admin"):
            by_country[p["adm0_a3"]][p["geonunit"]].append(shapely.make_valid(shape(f["geometry"])))
    out = {}
    for code, parts_ in by_country.items():
        if len(parts_) < 2:
            continue
        lands = {name: shapely.union_all(found) for name, found in parts_.items()}
        largest = max(lands.values(), key=lambda g: g.area)
        near = {n: g for n, g in lands.items() if g.distance(largest) <= NATION_NEAR}
        if len(near) >= 2:
            out[code] = near
    return out


def nation_names(nations: dict, refresh: bool = False) -> dict[str, dict[str, str]]:
    """Each nation's names in the page's languages from Wikidata (CC0), by its English name and
    its country's ISO 3166-2 prefix ("Scotland", "GB-": Écosse, Scotland, Schottland…), as
    NATIONS_FILE keeps them; the nations it lacks asked (all with `refresh`), then kept."""
    kept = {} if refresh or not NATIONS_FILE.is_file() else json.loads(NATIONS_FILE.read_text(encoding="utf-8"))
    kept = {k: names for k, names in kept.items() if isinstance(names, dict)}  # (kept before by language: asked again)
    for code, parts_ in sorted(nations.items()):
        for name in sorted(parts_):
            key = f"{code}:{name}"
            if key in kept:
                continue
            query = (
                f'SELECT ?l WHERE {{ ?i rdfs:label "{name}"@en; wdt:P300 ?c. ?i rdfs:label ?l. '
                'FILTER(LANG(?l) IN ("fr","en","de","es","it","pt")) }'
            )
            url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
            found: dict = {}
            for b in download(f"wikidata-nation-{code}-{fold(name)}.json", None, url)["results"]["bindings"]:
                found.setdefault(b["l"]["xml:lang"], b["l"]["value"])
            kept[key] = {lang: found[lang] for lang in CLDR_LANGUAGES if lang in found}
    written(NATIONS_FILE, (json.dumps(dict(sorted(kept.items())), ensure_ascii=False, indent=1) + "\n").encode())
    return kept


def regions(admin1: dict, wikidata: dict | None = None, nations: dict | None = None) -> dict[str, dict]:
    """Per country: its first-level divisions (France's départements, the United States'
    states), and the groups Natural Earth gives them (France's régions), simplified together
    (shapely's coverage_simplify: a border shared stays one line); each by its names in the
    page's languages, Natural Earth's and Wikidata's (`wikidata`, by ISO code: "Pouilles",
    "Puglia" for Natural Earth's "Apulia")."""
    wikidata = wikidata or {}
    by_country: dict = defaultdict(list)
    for feature in admin1["features"]:
        if feature["geometry"]:
            by_country[feature["properties"]["adm0_a3"]].append(feature)
    out = {}
    for code, features in by_country.items():
        shapes = [shapely.make_valid(shape(f["geometry"])) for f in features]
        # Drawn as the country's largest part can show (the United States' lower 48, not
        # Alaska and the Aleutians across the Pacific: Rhode Island stays itself)
        detail = tolerance(max((g for shape_ in shapes for g in parts(shape_)), key=lambda g: g.area))
        units = []
        simple = simplified_together(shapes, detail)
        for f, g in zip(features, simple, strict=True):
            p = f["properties"]
            drawn = area_of(g, simplify=detail)
            if drawn:
                code_ = iso_code(p.get("iso_3166_2"))
                more = wikidata.get(code_, {})
                own = names(p, p["name"], p.get("gn_name") or "", p.get("woe_name") or "")
                unit = named(list(dict.fromkeys([*own, *more.values()])), drawn)
                # (its ISO 3166-2 code a key too: "FR-29", "US-TX")
                unit["k"] = sorted(set(unit["k"]) | ({fold(code_)} if code_ else set()))
                units.append(tagged(unit, more, in_languages(p)))
        members: dict = defaultdict(list)
        group_codes: dict = {}
        for f, g in zip(features, shapes, strict=True):
            if (f["properties"].get("region") or "").strip():
                members[f["properties"]["region"].strip()].append(g)
                group_codes.setdefault(f["properties"]["region"].strip(), iso_code(f["properties"].get("region_cod")))
        groups = []
        if len(members) > 1:
            group_names = list(members)
            merged = [shapely.union_all(members[n]) for n in group_names]
            for n, g in zip(group_names, simplified_together(merged, detail), strict=True):
                drawn = area_of(g, simplify=detail)
                if drawn:
                    more = wikidata.get(group_codes[n], {})
                    group = named(list(dict.fromkeys([*more.values(), n])), drawn)
                    group["k"] = sorted(set(group["k"]) | ({fold(group_codes[n])} if group_codes[n] else set()))
                    groups.append(tagged(group, more))
        # the country's nations (Scotland, Flanders) as groups too, with their names
        country_parts = (nations or {}).get(code, {})
        if country_parts:
            part_names = sorted(country_parts["lands"])
            merged = [country_parts["lands"][n] for n in part_names]
            for n, g in zip(part_names, simplified_together(merged, detail), strict=True):
                drawn = area_of(g, simplify=detail)
                if drawn:
                    more = country_parts["names"].get(n, {})
                    groups.append(tagged(named(list(dict.fromkeys([*more.values(), n])), drawn), more))
        if units:
            out[code] = {"units": units, "groups": groups, "outline": {"r": outer_rings(simple, detail)}}
    return out


def outer_rings(simple: list, detail: float) -> list:
    """A country's outline as its regions draw it: the outer rings of their union (simplified
    together, a border shared one line: their outer edges' own points), its parts too small to
    see left out as a region's are. The map draws the country so when it draws its regions: its
    outline (Natural Earth's 1:50m country, simplified alone) would be another, coarser line."""
    return _outer_rings(shapely.union_all(simple), detail)


def _outer_rings(union, detail: float) -> list:
    """outer_rings' of the regions' union, made already."""
    polygons = sorted((g for g in parts(union) if g.geom_type == "Polygon"), key=lambda g: -g.area)
    kept = [g for g in polygons if g.area >= (3 * detail) ** 2] or polygons[:1]
    rings = one_side([ring for g in kept for ring in on_grid(g)])
    return [ints(r) for r in rings if len(r) >= 3]


def fine_waters(fine: dict, lands: dict, countries: dict) -> dict[str, list]:
    """The waters each country's fine outline closes (`lands`: fine_outlines'; `fine`:
    finer_countries'; `countries`: atlas.cbor's), drawn as water over it as a regioned country's
    are: a river's tidal reach or an inlet whose mouth its banks' rounding narrows to nothing (the
    Garonne below Bordeaux, the sea's at 1:10m), filled as land by the outline, its outer rings
    alone; another country's land in one taken out (San Marino in Italy's); a far part's none
    (its rings its country's, cut)."""
    shapes = {
        f["properties"]["ADM0_A3"]: shapely.make_valid(shape(f["geometry"])) for f in fine["features"] if f["geometry"]
    }
    codes = list(shapes)
    tree = shapely.STRtree([shapes[c] for c in codes])
    out = {}
    for code in lands:
        if code not in shapes or "t" in countries.get(code, {}):
            continue
        g = shapes[code]
        if not any(p.interiors for p in parts(g) if p.geom_type == "Polygon"):
            continue
        others = [shapes[codes[i]] for i in tree.query(g) if codes[i] != code]
        waters = closed_waters(g, FINE_TOLERANCE, others)
        if waters:
            out[code] = waters
    return out


FAR_REACH = 0.3  # degrees: a far part's own rings grown by this, its country's fine outline cut to them


def fine_outlines(fine: dict, countries: dict) -> dict[str, list]:
    """Each country's outline for a regional map (`fine`: finer_countries' at FINE_TOLERANCE,
    simplified together as the atlas's are, a border two share one line): those of `countries`
    (atlas.cbor's) that keep more points so. A small country among others (Luxembourg, Andorra,
    San Marino) too, its border its neighbours' fine one: left out, it kept its own beside theirs,
    a few km² of each in the other; an island refine_small outlined from the 1:10m regions keeps
    those, finer still. A far part ("t": Alaska, Svalbard, French Guiana, Kaliningrad) its
    country's fine outline where it lies (its own rings grown by FAR_REACH): its border its
    neighbours' fine one too (Alaska's with Canada's); it kept its own, a 400th of its extent
    (Alaska's 0.1°), angular on a map of Svalbard or in an inset."""
    out = {}
    own = {f["properties"]["ADM0_A3"]: f for f in fine["features"] if f["geometry"]}
    for code, f in own.items():
        c = countries.get(code)
        if c is None or "t" in c:
            continue
        rings = outline(f["geometry"], simplified_already=f["properties"].get("_simplified", False))
        if rings and sum(len(r) for r in rings) > sum(len(r) for r in c["r"]):
            out[code] = rings
    for code, c in countries.items():
        home = own.get(c.get("o")) if "t" in c else None
        if home is None:
            continue
        where = shapely.union_all(
            [shapely.Polygon([(x / SCALE, y / SCALE) for x, y in r]).buffer(0) for r in c["r"] if len(r) >= 3]
        ).buffer(FAR_REACH)
        cut = shapely.make_valid(shape(home["geometry"])).intersection(where)
        polygons = [g for g in parts(cut) if g.geom_type == "Polygon" and not g.is_empty]
        if not polygons:
            continue
        geometry = json.loads(shapely.to_geojson(shapely.MultiPolygon(polygons)))
        rings = outline(geometry, simplified_already=True)
        if rings and sum(len(r) for r in rings) > sum(len(r) for r in c["r"]):
            out[code] = rings
    return out


def fine_regions(admin1: dict, nations: dict | None = None) -> dict[str, dict]:
    """Each country's regions for a regional map: `regions`' units, groups and outline, in their
    order (a region found by its place in regions/<code>.cbor drawn by the same place here), each
    its rings simplified together at FINE_TOLERANCE; one that keeps no ring so, regions' own."""
    by_country: dict = defaultdict(list)
    for feature in admin1["features"]:
        if feature["geometry"]:
            by_country[feature["properties"]["adm0_a3"]].append(feature)
    out = {}
    # (every country's regions, made valid once: its own below, and another country's land taken
    # out of the waters one's regions close: Lesotho, in South Africa's, is no lake)
    shapes_of = {code: [shapely.make_valid(shape(f["geometry"])) for f in fs] for code, fs in by_country.items()}
    lands = [(code, g) for code, shapes in shapes_of.items() for g in shapes]
    tree = shapely.STRtree([g for _, g in lands])

    def kept(shapes: list, detail: float, fine_detail: float, fines: list | None = None) -> list:
        """The rings of those `regions` draws (its own simplification's), the fine ones (`fines`,
        when made already)."""
        rings = []
        fines = simplified_together(shapes, fine_detail) if fines is None else fines
        for g, fine in zip(simplified_together(shapes, detail), fines, strict=True):
            if area_of(g, simplify=detail):
                rings.append((area_of(fine, simplify=fine_detail) or area_of(g, simplify=detail))["r"])
        return rings

    for code, features in by_country.items():
        shapes = shapes_of[code]
        largest = max((g for shape_ in shapes for g in parts(shape_)), key=lambda g: g.area)
        # (the fine regions as fine as the countries' fine outlines, FINE_TOLERANCE, whatever the
        # country's size: Russia's at its extent over FINE_DETAIL, 0.15°, coarser than its own
        # outline, ran beside Poland's and Lithuania's fine ones around Kaliningrad)
        detail, fine_detail = tolerance(largest), FINE_TOLERANCE
        fines = simplified_together(shapes, fine_detail)
        units = kept(shapes, detail, fine_detail, fines)
        members: dict = defaultdict(list)
        for f, g in zip(features, shapes, strict=True):
            if (f["properties"].get("region") or "").strip():
                members[f["properties"]["region"].strip()].append(g)
        groups = kept([shapely.union_all(members[n]) for n in members], detail, fine_detail) if len(members) > 1 else []
        country_parts = (nations or {}).get(code, {})
        if country_parts:
            groups += kept([country_parts["lands"][n] for n in sorted(country_parts["lands"])], detail, fine_detail)
        if units:
            near = tree.query(shapely.box(*shapely.total_bounds(shapes)))
            others = [lands[i][1] for i in near if lands[i][0] != code]
            outline_, holes = outer_rings_and_holes(fines, fine_detail, others)
            out[code] = {"u": units, "g": groups, "o": outline_} | ({"h": holes} if holes else {})
    return out


def outer_rings_and_holes(simple: list, detail: float, others: list = ()) -> tuple[list, list]:
    """outer_rings', and the holes their union leaves that are no smaller than a part kept (a
    water the regions surround: Lac Saint-Pierre, the Limfjord), drawn as water over the land the
    outline fills; another country's land in one (`others`: Lesotho in South Africa's, an
    enclave) taken out, never drawn as water; each on the grid, as outer_rings'."""
    union = shapely.union_all(simple)
    return _outer_rings(union, detail), closed_waters(union, detail, others)


def closed_waters(union, detail: float, others: list = ()) -> list:
    """The holes a land's outline leaves (`union`, made already) that are no smaller than a part
    kept, on the grid as its outline is: outer_rings_and_holes' (a region's), fine_waters' (a
    country's)."""
    least = (3 * detail) ** 2
    # (on the grid first, as the outline is: a river its banks' rounding closes, the St. Lawrence
    # at Quebec, leaves the water upstream a hole of the outline, Lac Saint-Pierre, never of the
    # union before it)
    snapped = [
        g
        for p in parts(union)
        if p.geom_type == "Polygon"
        for g in parts(shapely.set_precision(shapely.make_valid(p), 1 / SCALE))
    ]
    waters = [shapely.Polygon(hole) for g in snapped if g.geom_type == "Polygon" for hole in g.interiors]
    # (the others' land made only when a water may lie on it: most countries' outlines have no hole)
    # (and of those only that touch one: Lesotho, not all of South Africa's neighbours)
    touching = [o for o in others if any(o.intersects(w) for w in waters)]
    land = shapely.union_all(touching) if touching else None
    waters = [w.difference(land) if land is not None and w.intersects(land) else w for w in waters]
    holes = [
        list(g.exterior.coords)[:-1]
        for w in waters
        for g in parts(shapely.set_precision(shapely.make_valid(w), 1 / SCALE))
        if g.geom_type == "Polygon" and g.area >= least
    ]
    return [ints(r) for r in one_side(holes) if len(r) >= 3]


# A country's far parts (its overseas departments, its archipelagos across the sea): places
# of their own, found by their names like a country, drawn by their land, "o" their country
ISLAND_KINDS = {"Island", "Island group"}  # Natural Earth's reliefs that name an archipelago
GROUP_CODES = {"Canary Is.": "IC"}  # a group Natural Earth names only so: its CLDR code
FAR_SHARE = 0.25  # a far part's land holds less than this of its country's


SMALL_LAND = 3  # degrees: a land smaller than this across drawn from the 1:10m regions, by its own size
FINE = 0.004  # degrees: the least a small land's outline is simplified by


def fine_rings(geometry) -> list:
    """A small land's rings as an inset magnifies it: Natural Earth's 1:10m outline, each part
    simplified by its own size (a 400th of it, FINE at least), not the countries' scale (La
    Réunion an island, not a heptagon; Saint Helena beside Ascension); the parts too small to
    see beside the largest left out, but the largest (beside its size on one side of the 180th
    meridian: Alaska's islands kept)."""
    x0, y0, x1, y1 = extent(geometry)
    least = (3 * max(FINE, max(x1 - x0, y1 - y0) / DETAIL)) ** 2
    polygons = sorted((g for g in parts(geometry) if g.geom_type == "Polygon"), key=lambda g: -g.area)
    kept = [g for g in polygons if g.area >= least] or polygons[:1]
    simple = []
    for g in kept:
        a0, b0, a1, b1 = g.bounds
        g = g.simplify(max(FINE, max(a1 - a0, b1 - b0) / DETAIL))
        if g.geom_type == "Polygon" and not g.is_empty:
            simple += on_grid(g)
    rings = []
    for ring in one_side(simple):
        points = ints(ring)
        points = [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]
        if len(points) >= 3 and area(points) > 0:
            rings.append(points)
    return rings


def refine_small(countries: dict, admin1: dict) -> None:
    """The islands smaller than SMALL_LAND across (Bermuda, Saint Helena, the Caymans,
    Malta): their outlines from the 1:10m regions, by their own size; a land with a border
    keeps its country's outline, its neighbours' (Luxembourg's border one line)."""
    by_country: dict = defaultdict(list)
    for f in admin1["features"]:
        if f["geometry"]:
            by_country[f["properties"]["adm0_a3"]].append(shapely.make_valid(shape(f["geometry"])))
    lands = {code: shapely.union_all(found) for code, found in by_country.items()}
    tree_codes = list(lands)
    tree = shapely.STRtree([lands[c] for c in tree_codes])
    for code, c in countries.items():
        (x0, y0, x1, y1) = c["b"]
        if code not in lands or max(x1 - x0, y1 - y0) >= SMALL_LAND * SCALE:
            continue
        near = tree.query(lands[code], predicate="dwithin", distance=0.05)
        if any(tree_codes[i] != code for i in near):
            continue
        rings = fine_rings(lands[code])
        if rings:
            c |= {"r": rings, "b": box(rings), "f": box(main_rings(rings))}


def territories(admin1: dict, countries: dict, usual: dict, relief: dict) -> dict:
    """Each country's first-level divisions lying farther than NEAR from its main part
    (Guadeloupe, the Azores, Hawaii, Svalbard, the Galápagos), or their groups when all of a
    group is (the Canaries, not their two provinces), or those of one ISO code (the Caribbean
    Netherlands: Bonaire, Saba, Sint Eustatius): their names (Natural Earth's, CLDR's by
    their code, an archipelago's that covers them), the country's rings on them (else their
    own), "o" the country's code, "t" a part of it, "w" one drawn whenever its country is (in a
    region of the country's main land: Alaska and Hawaii among the West's states)."""
    islands = [
        (names(p, p["NAME"], p.get("NAMEALT") or ""), shapely.make_valid(shape(f["geometry"])))
        for f in relief["features"]
        if (p := f["properties"]).get("FEATURECLA") in ISLAND_KINDS and f["geometry"]
    ]
    by_country: dict = defaultdict(list)
    for f in admin1["features"]:
        if f["geometry"] and f["properties"]["adm0_a3"] in countries:
            by_country[f["properties"]["adm0_a3"]].append(f)
    taken = {key for c in countries.values() for key in c["k"]}
    out: dict = {}
    for code, features in sorted(by_country.items()):
        (x0, y0, x1, y1) = countries[code]["f"]

        def far(g, x0=x0, y0=y0, x1=x1, y1=y1) -> bool:
            # (its bounds on one side of the 180th meridian: Alaska's across it were the whole
            # world's width, never far from the contiguous states)
            (a0, b0, a1, b1) = (round(v * SCALE) for v in extent(g))
            gaps = [max(a0 - x1, x0 - a1, b0 - y1, y0 - b1)]
            gaps += [max(a0 + d - x1, x0 - a1 - d, b0 - y1, y0 - b1) for d in (-360 * SCALE, 360 * SCALE)]
            return min(gaps) > NEAR * SCALE

        units = [(f["properties"], shapely.make_valid(shape(f["geometry"]))) for f in features]
        # (a part, not a half of the country: the divisions near each other one land, those of
        # a land as large as FAR_SHARE of the country never far: Peninsular Malaysia, Svalbard
        # is)
        # (their sizes on the ground: a degree of longitude shortened by its latitude's cosine)
        sizes = [g.area * math.cos(math.radians(g.centroid.y)) for _, g in units]
        whole = sum(sizes)
        lands = list(range(len(units)))

        def root(i: int, lands: list = lands) -> int:
            while lands[i] != i:
                i = lands[i]
            return i

        for i, (_, a) in enumerate(units):
            for j in range(i):
                if shapely.distance(a, units[j][1]) <= NEAR:
                    lands[root(i)] = root(j)
        land_area: dict = defaultdict(float)
        for i in range(len(units)):
            land_area[root(i)] += sizes[i]
        large = {id(units[i][0]) for i in range(len(units)) if land_area[root(i)] >= FAR_SHARE * whole}

        def apart(g, p=None, far=far, large: set = large) -> bool:
            return far(g) and id(p) not in large

        if not any(apart(g, p) for p, g in units):
            continue

        # (the country's own regions, Natural Earth's groups of its divisions, its main land's,
        # each with its divisions' kind: a far part of a kind in one of them is a part of the
        # country like its main land, a state among the West's states, drawn whenever the
        # country is; one in a region of its own or none, or of another kind (an overseas or
        # autonomous land, an outlying island), only when asked)
        def kind(p: dict) -> tuple[str, str]:
            return ((p.get("region") or "").strip(), (p.get("type_en") or "").strip())

        home = {kind(p) for p, g in units if not apart(g, p) and all(kind(p))}
        pieces = []  # (names, CLDR code or "", properties, geometry, a single division)
        members: dict = defaultdict(list)
        for p, g in units:
            if (p.get("region") or "").strip():
                members[p["region"].strip()].append((p, g))
        grouped = set()
        for name, found in members.items():
            if len(found) > 1 and all(apart(g, p) for p, g in found):
                pieces.append(
                    ([name], GROUP_CODES.get(name, ""), found[0][0], shapely.union_all([g for _, g in found]), False)
                )
                grouped |= {id(p) for p, _ in found}
        # (of one ISO code: "NL-BQ1", "NL-BQ2", "NL-BQ3" the Caribbean Netherlands, "BQ")
        by_iso: dict = defaultdict(list)
        for p, g in units:
            iso = re.sub(r"\d+$", "", (p.get("iso_3166_2") or "").split("-")[-1])
            if apart(g, p) and id(p) not in grouped and len(iso) == 2 and iso.isalpha():
                by_iso[iso].append((p, g))
        for iso, found in by_iso.items():
            if len(found) > 1:
                pieces.append(([], iso, found[0][0], shapely.union_all([g for _, g in found]), False))
        for p, g in units:
            if apart(g, p) and id(p) not in grouped:
                iso = (p.get("iso_3166_2") or "").split("-")[-1]
                pieces.append(
                    (
                        names(p, p["name"], p.get("gn_name") or "", p.get("woe_name") or ""),
                        iso if len(iso) == 2 else "",
                        p,
                        g,
                        True,
                    )
                )
        for own, iso, p, g, single in pieces:
            # CLDR's names of its code when they are its own (FR-GP: Guadeloupe) or it has none
            # of its own (BQ, IC), an archipelago's covering most of it
            cldr = usual.get(iso, []) if iso.isalpha() and len(iso) == 2 else []
            folded = {fold(n) for n in own}
            more = list(cldr) if not own or not single or folded & {fold(n) for n in cldr} else []
            # (an archipelago that is it, most of each within the other: the Canaries, Hawaii)
            same = [
                island_names
                for island_names, island in islands
                if island.intersects(g) and island.intersection(g).area >= 0.5 * max(island.area, g.area)
            ]
            all_names = list(dict.fromkeys([*more, *own, *(n for found in same for n in found)]))
            keys = {fold(n) for n in all_names} - taken
            if not keys:
                continue
            # Its own outline, as an inset magnifies it (its country's is drawn at its scale)
            rings = fine_rings(g)
            if not rings:
                continue
            key = p.get("gu_a3") if single else None
            name = (
                key
                if key and key != code and key not in countries and key not in out
                else f"{code}-{fold(all_names[0]).replace(' ', '-')}"
            )
            out[name] = {
                "n": all_names,
                "k": sorted(keys),
                "b": box(rings),
                "f": box(main_rings(rings)),
                "r": rings,
                "o": code,
                "t": 1,
            } | ({"w": 1} if single and kind(p) in home else {})
            tagged(out[name], usual_in_languages(usual, iso) if more else {}, in_languages(p))
            taken |= keys
    return out


def small_lands(admin1: dict, countries_geo: dict, countries: dict, usual: dict) -> dict:
    """The lands too small for the countries' scale that Natural Earth's regions have (Monaco,
    the Vatican, Gibraltar, Sint Maarten, Tuvalu): countries of their own, by their names and
    CLDR's, "o" the country holding a dependency."""
    holders = {
        p["SOV_A3"]: p["ADM0_A3"]
        for f in countries_geo["features"]
        if (p := f["properties"])["ADMIN"] == p["SOVEREIGNT"] and p["ADM0_A3"] in countries
    }
    by_code: dict = defaultdict(list)
    for f in admin1["features"]:
        if f["geometry"] and f["properties"]["adm0_a3"] not in countries:
            by_code[f["properties"]["adm0_a3"]].append(f)
    taken = {key for c in countries.values() for key in c["k"]}
    # (CLDR's names of a code no country of the atlas has: Gibraltar's GI, not Australia's AU)
    held = {two_letters(f["properties"]) for f in countries_geo["features"]}
    out = {}
    for code, features in sorted(by_code.items()):
        p = features[0]["properties"]
        two = p.get("iso_a2") or ""
        own = names(p, p["admin"]) if len(features) > 1 else names(p, p["name"], p["admin"])
        cldr = usual.get(two, []) if two.isalpha() and two not in held else []
        all_names = list(dict.fromkeys([*cldr, *own]))
        keys = {fold(n) for n in all_names} - taken
        land = shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in features])
        rings = fine_rings(land)
        if not rings:  # (smaller than the atlas's hundredth of a degree: the Vatican, a square of it)
            x, y = round(land.centroid.x * SCALE), round(land.centroid.y * SCALE)
            rings = [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1]]]
        if not keys or not rings:
            continue
        land = {
            "n": all_names,
            "k": sorted(keys | {code.lower()}),
            "b": box(rings),
            "f": box(main_rings(rings)),
            "r": rings,
        }
        tagged(land, usual_in_languages(usual, two) if cldr else {}, in_languages(p))
        holder = holders.get(p.get("sov_a3"))
        if holder and holder != code:
            land["o"] = holder
        out[code] = land
        taken |= keys
    return out


# The world's parts a lesson names (East Asia, Latin America, Sub-Saharan Africa): groups of
# countries a map colours or names, by the United Nations' geoscheme (M49) as Natural Earth
# gives each country's, their names CLDR's (by their M49 code) and these; and two of usage
AREAS = {  # M49 code: Natural Earth's subregions (or continents, "*" before) it holds, more names
    "002": (("*Africa",), ()),
    "015": (
        ("Northern Africa",),
        ("Afrique septentrionale", "Afrique du Nord", "North Africa", "Nordafrika", "África del Norte", "Nordafrica"),
    ),
    "202": (("Western Africa", "Eastern Africa", "Middle Africa", "Southern Africa"), ("Afrique noire",)),
    "011": (
        ("Western Africa",),
        (
            "Afrique de l'Ouest",
            "West Africa",
            "Westafrika",
            "África Occidental",
            "Africa occidentale",
            "África Ocidental",
        ),
    ),
    "014": (
        ("Eastern Africa",),
        ("Afrique de l'Est", "East Africa", "Ostafrika", "África Oriental", "Africa orientale"),
    ),
    "017": (
        ("Middle Africa",),
        ("Afrique centrale", "Central Africa", "Zentralafrika", "África Central", "Africa centrale"),
    ),
    "018": (("Southern Africa",), ()),
    "019": (("*Americas",), ()),
    "021": (
        ("Northern America",),
        (
            "Amérique du Nord",
            "North America",
            "Nordamerika",
            "América del Norte",
            "America del Nord",
            "América do Norte",
        ),
    ),
    "013": (("Central America",), ()),
    "029": (("Caribbean",), ("Antilles", "West Indies", "Westindien", "Antillas", "Antille", "Antilhas", "Caraïbes")),
    "005": (("South America",), ()),
    "419": (("Central America", "Caribbean", "South America"), ()),
    "142": (("*Asia",), ()),
    "030": (
        ("Eastern Asia",),
        ("Asie de l'Est", "East Asia", "Ostasien", "Asia del Este", "Asia dell'Est", "Ásia do Leste"),
    ),
    "035": (("South-Eastern Asia",), ()),
    "034": (
        ("Southern Asia",),
        ("Asie du Sud", "South Asia", "Südasien", "Asia del Sur", "Asia meridionale", "Sul da Ásia"),
    ),
    "143": (("Central Asia",), ()),
    "145": (("Western Asia",), ("Asie de l'Ouest",)),
    "150": (("*Europe",), ()),
    "154": (
        ("Northern Europe",),
        ("Europe du Nord", "North Europe", "Nordeuropa", "Europa del Norte", "Europa del Nord"),
    ),
    "155": (("Western Europe",), ()),
    "039": (("Southern Europe",), ("Europe du Sud", "South Europe", "Südeuropa", "Europa del Sur", "Europa del Sud")),
    "151": (("Eastern Europe",), ("Europe de l'Est", "East Europe", "Osteuropa", "Europa del Este", "Europa dell'Est")),
    "009": (("*Oceania",), ()),
    "053": (("Australia and New Zealand",), ()),
}
USAGE_AREAS = [  # the Middle East and the Maghreb as French lessons draw them
    (
        (
            "Moyen-Orient",
            "Middle East",
            "Naher Osten",
            "Mittlerer Osten",
            "Oriente Medio",
            "Medio Oriente",
            "Médio Oriente",
            "Oriente Médio",
        ),
        (
            "EGY",
            "ISR",
            "PSX",
            "LBN",
            "SYR",
            "JOR",
            "IRQ",
            "IRN",
            "TUR",
            "SAU",
            "YEM",
            "OMN",
            "ARE",
            "QAT",
            "BHR",
            "KWT",
            "CYP",
        ),
    ),
    (("Maghreb", "Magreb", "Magrebe"), ("MAR", "DZA", "TUN")),
]


def areas(countries_geo: dict, countries: dict, usual: dict) -> list[dict]:
    """AREAS and USAGE_AREAS: their names (CLDR's, then theirs) and the countries they hold
    ("c", the atlas's codes; a dependency with its region, never a far part of a country)."""
    sub: dict = defaultdict(list)
    for f in countries_geo["features"]:
        p = f["properties"]
        if p["ADM0_A3"] in countries:
            sub[p["SUBREGION"]].append(p["ADM0_A3"])
            sub["*" + p["REGION_UN"]].append(p["ADM0_A3"])
    out = []
    taken = {key for c in countries.values() for key in c["k"]}
    for m49, (held, more) in AREAS.items():
        all_names = list(dict.fromkeys([*usual.get(m49, []), *more]))
        codes = sorted({code for h in held for code in sub[h]})
        out.append(tagged(named(all_names, {"c": codes}), usual_in_languages(usual, m49)))
    for all_names, codes in USAGE_AREAS:
        out.append(named(list(all_names), {"c": [c for c in codes if c in countries]}))
    # (a name a country or another area has too: theirs)
    seen = set(taken)
    for a in out:
        a["k"] = [k for k in a["k"] if k not in seen]
        seen |= set(a["k"])
    return [a for a in out if a["k"]]
