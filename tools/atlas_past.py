"""The past (tools/atlas.py, notosaurus-atlas-history): OpenHistoricalMap's states on each
layer's day (LAYERS), asked of its Overpass, their licences credited, their names from Wikidata
(BORDERS_FILE), the land OHM leaves to none filled (FILLS_FILE): a year's states found, filled
and written (past_states' stages)."""

import json
import re
import tomllib
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from atlas_archives import PACKAGES, PAST, ROOT, SHIPPED, TOMLS
from atlas_download import WIKIDATA, WIKIPEDIA, asked, download, written
from atlas_names import LANGUAGES, bare, english, fold, tagged, wikidata_languages
from atlas_shapes import (
    SCALE,
    SLIVER,
    SMALLEST,
    TOLERANCE,
    box,
    finer_enclaves,
    main_rings,
    outline,
    parts,
    polygonal,
    ring_shapes,
    simplified_together,
)
from shapely.ops import polygonize, polylabel

# The borders of past years (a map's `year`): OpenHistoricalMap's states (CC0) as they were on
# each layer's day, as its database stood on OHM_DATE, or the layer's own of OHM_DATES (the same
# atlas whatever day it is made).
# The land it leaves to no state: FILLS_FILE's. Their names from Wikidata (CC0), kept in
# BORDERS_FILE
OHM = "https://overpass-api.openhistoricalmap.org/api/interpreter"
OHM_DATE = "2026-11-01T00:00:00Z"
# A layer added since, with what OHM's contributors have drawn meanwhile (Burma, Kandy, the Cape,
# the Company's India of 1812): the day of its own its database is read at, the others' unmoved
OHM_DATES = {1812: "2026-12-28T00:00:00Z", 1840: "2026-12-28T00:00:00Z", 1850: "2026-12-28T00:00:00Z"}
OHM_BATCH = 12  # states asked at once: a layer's two hundred in one query, Overpass stops halfway
BORDERS_FILE = ROOT / "tools" / "atlas-borders.json"  # what Wikidata gave for the states, kept
# Each layer's land OHM leaves to no state is filled from FILLS_FILE: each state OHM lacks, by
# its Wikidata item (its names, CC0), made of
# today's countries (Natural Earth's ADM0_A3) or first-level divisions (their ISO 3166-2 codes),
# public domain, and kept to the land OHM leaves to none (OHM's borders never moved); its
# ruler, an EMPIRES name, when it was a colony; or that land joined to OHM's state that held it
# (`join`: its Wikidata item or English name, the Ottoman Empire's Libya); `within`, a box of a
# division's (west, south, east, north); `source`, what its borders and date were checked against;
# `approximate`, a state made of today's divisions (its borders theirs, not its own: dashed);
# `from`, OHM's state that has this land by mistake (its Wikidata item or English name: the
# Punjab, the Company's in OHM from 1835, the Sikhs' until 1849), taken from it as well
FILLS_FILE = ROOT / "tools" / "atlas-past-fills.json"
# Each layer: the day its borders are taken on, and the years it stands for; another year has none
LAYERS = {
    1812: ("1812-06-01", 1810, 1813),  # Napoleon's Empire at its largest, before the Russian campaign
    1815: ("1815-07-01", 1814, 1829),  # the Congress of Vienna's Europe
    1840: ("1840-11-10", 1830, 1847),  # Belgium, Greece, Latin America's states; California Mexico's, Texas a republic
    1850: ("1850-07-01", 1848, 1858),  # California the United States', before Italy's unity
    1866: ("1866-01-01", 1859, 1870),  # Italy made, Germany not yet
    1880: ("1880-07-01", 1871, 1884),  # after Germany's unity, before Africa's partition
    1900: ("1900-07-01", 1885, 1913),  # Africa partitioned
    1914: ("1914-07-01", 1914, 1918),
    1925: ("1925-07-01", 1919, 1937),  # between the wars
    1938: ("1938-07-01", 1938, 1938),  # after the Anschluss, before Munich
    1939: ("1939-08-31", 1939, 1939),  # the eve of the war: Bohemia-Moravia and Memel the Reich's, Poland whole
    1942: ("1942-07-01", 1940, 1944),  # Europe under Germany, Asia under Japan
    1946: ("1946-07-01", 1945, 1946),  # Germany's four zones
    # Decolonisation, its waves a layer each (a year drawn by its layer's day, a few years at most)
    1948: ("1948-07-01", 1947, 1948),  # India and Pakistan, Burma, Ceylon, Israel
    1950: ("1950-07-01", 1949, 1952),  # the two Germanies, the People's Republic of China, Indonesia
    1955: ("1955-07-01", 1953, 1955),  # Indochina's states, the two Vietnams
    1957: ("1957-07-01", 1956, 1958),  # Sudan, Morocco, Tunisia, Ghana
    1960: ("1960-07-01", 1959, 1960),  # the Cold War, before Africa's independences of that summer
    1963: ("1963-01-01", 1961, 1963),  # Africa's independences, Algeria
    1965: ("1965-07-01", 1964, 1966),  # Kenya, Zambia, Malawi, the Gambia
    1969: ("1969-01-01", 1967, 1970),  # Botswana, Lesotho, Mauritius, Swaziland, Equatorial Guinea
    1972: ("1972-07-01", 1971, 1973),  # Bangladesh, the Gulf's emirates
    1976: ("1976-07-01", 1974, 1978),  # the Portuguese Empire's end
    1985: ("1985-07-01", 1979, 1989),
    1990: ("1990-12-01", 1990, 1991),  # Germany one again, the Soviet Union not yet ended
}
# The states that ruled others, each by the names a colony's sources give it (OHM's
# colony_of, Wikidata's "part of" and "country", FILLS_FILE's ruler), the first word of a
# colony's name ("British Raj") last of each
EMPIRES = (
    (
        "United Kingdom of Great Britain and Ireland",
        "United Kingdom",
        "British Empire",
        "Britain",
        "Great Britain",
        "GB",
        "UK",
        "British",
    ),
    (
        "France",
        "French Republic",
        "Kingdom of France",
        "French State",
        "French Empire",
        "First French Empire",
        "Second French Empire",
        "French Second Republic",
        "French Third Republic",
        "Bourbon Restoration in France",
        "July Monarchy",
        "Vichy France",
        "French Fourth Republic",
        "French colonial empire",
        "French Union",
        "Overseas France",
        "FR",
        "French",
    ),
    ("German Empire", "German Reich", "Germany", "Nazi Germany", "Weimar Republic", "German colonial empire", "German"),
    ("Kingdom of Italy", "Italy", "Fascist Italy", "Italian Empire", "Italian colonial empire", "IT", "Italian"),
    ("Portugal", "Kingdom of Portugal", "First Portuguese Republic", "Estado Novo", "Portuguese Empire", "Portuguese"),
    ("Spain", "Kingdom of Spain", "Spanish Empire", "Spanish"),
    ("Kingdom of the Netherlands", "Netherlands", "United Kingdom of the Netherlands", "Dutch Empire", "Dutch"),
    ("Belgium", "Belgian Empire", "Belgian"),
    ("Empire of Japan", "Japan", "Japanese"),
    ("United States", "United States of America", "USA", "US", "American"),
    ("Russian Empire", "Russia", "Russian"),
    ("Soviet Union", "USSR", "Soviet"),
    ("Denmark", "Kingdom of Denmark", "Danish"),
    ("Ottoman Empire", "Ottoman"),
    ("Union of South Africa", "South Africa"),
    ("New Zealand", "Dominion of New Zealand"),
)
# An empire's dominions that OHM gives as states of their own (Australia: a "country" of 1914,
# no colony_of): the empire they belonged to (EMPIRES' names), by their Wikidata item, until
# the year they left it (Australia and New Zealand's 1942 still in the British Empire), no
# empire's after it (OHM's colony_of kept on Canada until 1982)
DOMINIONS = {
    "Q408": ("British", 1948),  # Australia
    "Q16": ("British", 1948),  # Canada
    "Q2594990": ("British", 1948),  # New Zealand
    "Q193619": ("British", 1948),  # the Union of South Africa
    "Q38610": ("British", 1949),  # Newfoundland
}
# What OHM calls a state of its own (its place or border_type): Wikidata's "country" never
# makes it a colony (Brazil, the Portuguese Empire's once). (Not a federation: most were a
# colony's, French West Africa's, Indochina's)
SOVEREIGN = {"country", "nation", "kingdom", "empire", "republic", "grand_duchy", "principality"}
# A land a state ruled named as a whole that is two countries today (Korea, Japan's), by the
# English name of either
WHOLE = dict.fromkeys(("North Korea", "South Korea"), "Corée|Korea|Corea|Coreia")
# OHM's colonies that say nowhere whose they were (no colony_of, no Wikidata item)
RULED = {
    "Federation of Nigeria": "United Kingdom",  # (an "autonomous federation", British until 1960)
    "Indochinese Union": "France",
    "Indochinese Federation": "France",
    "Philippine Executive Commission": "Japan",
}
# OHM's states Wikidata has no item for, by OHM's English name: ALSO gives them their short names
OHM_ONLY = ("North Vietnam", "Empire of Japan", "Japan")
# Wikidata's items OHM gives a past state that stand for another one before a year: the
# names of the article given instead (China's republic before 1949 given Taiwan's)
ITEMS = {"Q865": (1949, "Republic of China (1912–1949)")}
# The Wikidata item of a state OHM gives another's, by its relation (the name it would be drawn
# with): Yemen, one from 1990, given the United Arab Emirates' (Natural Earth has its own); the
# Second Republic of 1848, the Second Empire's; Peru from 1840, "the history of Peru from 1821 to
# 1842"; the July Monarchy, the Restoration's; Cuba and Puerto Rico from 1823, New Spain's, Mexico
# by then; Mexico of 1849 to 1854, a republic's of its history; Denmark from 1815 to 1851,
# "Unitary State", its realm's own form
ITEM_OF = {
    2905946: "Q805",
    2742092: "Q58326",
    2913637: "Q58202",
    2851023: "Q419",
    2845857: "Q2039931",
    2841936: "Q96",
    2870400: "Q756617",
}
# OHM's lands two states claimed, given to one of them (its item), by their relation: neither's,
# drawn without a name (from Texas's independence to its joining the United States, the land from
# the Nueces to the Rio Grande and Santa Fe, which Mexico still administered)
DISPUTED = {2693046}
# The short names a state goes by (a page's « URSS », « RDA », « Allemagne » in 1914), by its
# English name (Wikidata's)
GERMANY = "Allemagne|Germany|Deutschland|Alemania|Germania|Alemanha"
RUSSIA = "Russie|Russia|Russland|Rusia|Rússia"
ITALY = "Italie|Italy|Italien|Italia|Itália"
AUSTRIA = "Autriche|Austria|Österreich|Áustria"
POLAND = "Pologne|Poland|Polen|Polonia|Polônia|Polónia"
SOVIET = "URSS|USSR|UdSSR|SSSR|Union soviétique|Soviet Union"
CZECHOSLOVAKIA = "Tchécoslovaquie|Czechoslovakia|Tschechoslowakei|Checoslovaquia|Cecoslovacchia|Checoslováquia"
YUGOSLAVIA = "Yougoslavie|Yugoslavia|Jugoslawien|Iugoslavia|Jugoslávia"
BRITAIN = "Royaume-Uni|United Kingdom|Vereinigtes Königreich|Reino Unido|Regno Unito|Grande-Bretagne|Great Britain"
TURKEY = "Turquie|Turkey|Türkei|Turquía|Turchia|Turquia"
CHINA = "Chine|China|Cina"
JAPAN = "Japon|Japan|Japón|Giappone|Japão"
FRANCE = "France|Frankreich|Francia|França"
INDOCHINA = "Indochine française|Indochine|French Indochina|Indochina|Französisch-Indochina|Indochina francesa"
NETHERLANDS = "Pays-Bas|Netherlands|Niederlande|Países Bajos|Paesi Bassi|Países Baixos|Hollande|Holland"
ALSO = {
    "German Empire": GERMANY,
    "Russian Empire": RUSSIA,
    "Soviet Union": SOVIET,
    "Kingdom of Italy": ITALY,
    "Fascist Italy": ITALY,
    "Kingdom of Serbs, Croats and Slovenes": YUGOSLAVIA,
    "Indochinese Union": INDOCHINA,
    "Indochinese Federation": INDOCHINA,
    "United Kingdom of the Netherlands": NETHERLANDS,
    "Kingdom of the Netherlands": NETHERLANDS,
    "People's Republic of China": CHINA,
    "Bourbon Restoration in France": FRANCE + "|Royaume de France",
    "July Monarchy": FRANCE + "|Royaume de France",
    "First French Empire": FRANCE + "|Premier Empire|Empire napoléonien|Napoleonic Empire|Napoleonisches Kaiserreich"
    "|Imperio napoleónico|Impero napoleonico|Império napoleónico",
    "French Second Republic": FRANCE + "|Deuxième République",
    "Second French Empire": FRANCE + "|Second Empire",
    "French Third Republic": FRANCE,
    "Vichy France": FRANCE + "|France de Vichy|régime de Vichy|État français",
    "French Fourth Republic": FRANCE,
    "German Reich": GERMANY + "|Reich|Troisième Reich|Third Reich|Drittes Reich|république de Weimar|Weimar Republic"
    "|Weimarer Republik|República de Weimar|Repubblica di Weimar",  # (one item from 1919 to 1945)
    "Japan": JAPAN,
    "Polish People's Republic": POLAND,
    "Austrian Empire": AUSTRIA,
    "Kingdom of Prussia": "Prusse|Prussia|Preußen|Prusia|Prússia",
    "United Kingdom of Great Britain and Ireland": BRITAIN,
    "United Kingdom": BRITAIN,
    "Ottoman Empire": "Empire turc|Turquie",
    # (the states of Germany and Italy before their unity, and of 1850: a page's short names)
    "Kingdom of Bavaria": "Bavière|Bavaria|Bayern|Baviera",
    "Kingdom of Saxony": "Saxe|Saxony|Sachsen|Sajonia|Sassonia|Saxônia|Saxónia",
    "Kingdom of Württemberg": "Wurtemberg|Württemberg|Vurtemberg|Vurtemberga",
    "Grand Duchy of Baden": "Bade|Baden",
    "Kingdom of Westphalia": "Westphalie|Westphalia|Westfalen|Westfalia|Vestfalia|Vestfália",
    "Duchy of Nassau": "Nassau",
    "Duchy of Warsaw": "grand-duché de Varsovie|Grand Duchy of Warsaw|Großherzogtum Warschau|Gran Ducado de Varsovia"
    "|Granducato di Varsavia|Grão-Ducado de Varsóvia",
    "Congress Poland": POLAND,
    "Kingdom of Sardinia": "Piémont-Sardaigne|Sardaigne|Piémont|Piedmont-Sardinia|Sardinia|Sardinien-Piemont|Sardinien"
    "|Piamonte-Cerdeña|Cerdeña|Piemonte-Sardegna|Regno di Sardegna|Sardegna|Piemonte-Sardenha|Sardenha",
    "Kingdom of the Two Sicilies": "Deux-Siciles|Two Sicilies|Beider Sizilien|Dos Sicilias|Due Sicilie|Duas Sicílias",
    "Kingdom of Naples": "Naples|Neapel|Nápoles|Napoli",
    "Kingdom of Sicily": "Sicile|Sicily|Sizilien|Sicilia|Sicília",
    "Grand Duchy of Tuscany": "Toscane|Tuscany|Toskana|Toscana",
    "Duchy of Parma and Piacenza": "Parme|Parma|duché de Parme|Duchy of Parma|Ducato di Parma",
    "Duchy of Modena and Reggio": "Modène|Modena|Módena|duché de Modène|Duchy of Modena|Ducato di Modena",
    "Kingdom of Greece": "Grèce|Greece|Griechenland|Grecia|Grécia",
    "Argentine Confederation": "Argentine|Argentina|Argentinien",
    "Province of Canada": "Canada|Kanada|Canadá",
    "Company rule in India": "Inde britannique|Inde|British India|India|Britisch-Indien|Indien|India británica"
    "|India britannica|Índia Britânica|Índia",
    "Qajar Iran": "Perse|Persia|Persien|Pérsia",
    "Joseon": "Corée|Korea|Corea|Coreia",
    "Republic of Texas": "Texas",
    "Republic of New Granada": "Nouvelle-Grenade|Neugranada|Nuova Granada|Nova Granada",
    "Republic of Haiti (1820–1849)": "Haïti|Haiti|Haití",
    "Second Empire of Haiti": "Haïti|Haiti|Haití",
    "Free City of Kraków": "Cracovie|Kraków|Cracow|Krakau|Cracovia|Cracóvia",
    "Duchy of Lucca": "Lucques|Lucca",
    "French Algeria": "Algérie|Algeria|Algerien|Argelia|Argélia",
    "Rattanakosin Kingdom": "Siam|Sião",
    "Turkey": TURKEY,
    "Empire of Japan": JAPAN,
    "Qing dynasty": CHINA + "|Empire chinois",
    "Republic of China (1912–1949)": CHINA,
    "Second Polish Republic": POLAND,
    "First Czechoslovak Republic": CZECHOSLOVAKIA,
    "Czechoslovak Socialist Republic": CZECHOSLOVAKIA,
    "Third Czechoslovak Republic": CZECHOSLOVAKIA,
    "Czech and Slovak Federal Republic": CZECHOSLOVAKIA,
    "Kingdom of Yugoslavia": YUGOSLAVIA,
    "Federal People's Republic of Yugoslavia": YUGOSLAVIA,
    "Socialist Federal Republic of Yugoslavia": YUGOSLAVIA,
    "Dominion of Newfoundland": "Terre-Neuve|Newfoundland|Neufundland|Terranova|Terra Nova",
    "French Senegal": "Sénégal|Senegal|Sénégal français|Französisch-Senegal|Senegal francés|Senegal francese",
    "British Raj": "Inde britannique|Empire des Indes|Raj britannique|British India|Britisch-Indien|India británica"
    "|India britannica|Índia Britânica",
    "Union of South Africa": "Union sud-africaine|Union de l'Afrique du Sud|Südafrikanische Union|Unión Sudafricana"
    "|Unione Sudafricana|União Sul-Africana",
    "North Vietnam": "Nord-Vietnam|Viêt Nam du Nord|Vietnam du Nord|Nordvietnam|Vietnam del Norte|Vietnam del Nord"
    "|Vietnã do Norte|Vietname do Norte",
    "South Vietnam": "Sud-Vietnam|Viêt Nam du Sud|Vietnam du Sud|Südvietnam|Vietnam del Sur|Vietnam del Sud"
    "|Vietnã do Sul|Vietname do Sul",
    "East Germany": "RDA|GDR|DDR|Allemagne de l'Est|Ostdeutschland|Germania Est",
    "West Germany": "RFA|FRG|BRD|Allemagne de l'Ouest|Westdeutschland|Germania Ovest",
    "Soviet occupation zone of Germany": "zone soviétique|zone d'occupation soviétique|Soviet zone"
    "|Soviet occupation zone|sowjetische Besatzungszone|SBZ|zona soviética|zona sovietica",
    "American occupation zone in Germany": "zone américaine|zone d'occupation américaine|American zone|US zone"
    "|amerikanische Besatzungszone|zona americana|zona estadounidense",
    "British occupation zone in Germany": "zone britannique|zone d'occupation britannique|British zone"
    "|britische Besatzungszone|zona británica|zona britannica|zona britânica",
    "French occupation zone in Germany": "zone française|zone d'occupation française|French zone"
    "|französische Besatzungszone|zona francesa|zona francese",
}
APPROXIMATE_NEAR = 0.01  # degrees: an approximate state's outline this near another's, or no state's, is shared
FAR = 0.8  # degrees: a past state's land farther from its own, on another country, a land it ruled (Korea, Japan's)
# degrees: such a land no farther, reached by land and with no name to give it, its own (East
# Prussia, the Reich's; not New Guinea's south-east, nearer Australia, over the sea)
NEAR = 1.1


def overpass_query(query: str, date: str = OHM_DATE) -> str:
    """An Overpass query as OpenHistoricalMap is asked it: as its database stood on `date`."""
    return f'[out:json][timeout:900][date:"{date}"];{query}'


class OverpassError(ValueError):
    """An Overpass answer that is not the whole answer: its "remark" says what stopped it
    (a runtime error, a timeout, out of memory), its elements cut short."""


def overpass_checked(raw: bytes) -> dict:
    """An Overpass answer read, refused (OverpassError) unless whole: JSON, its elements there,
    no remark (Overpass answers 200 with a remark when a query stops halfway)."""
    try:
        data = json.loads(raw)
    except ValueError as e:
        raise OverpassError(f"Overpass's answer is not JSON (cut short?): {e}") from e
    if not isinstance(data, dict) or "elements" not in data:
        raise OverpassError("Overpass's answer has no elements")
    if data.get("remark"):
        raise OverpassError(f"Overpass's answer is not whole: {data['remark']}")
    return data


def overpass(query: str) -> bytes:
    """What OpenHistoricalMap's Overpass answers `query` (overpass_query's), its bytes: a layer's
    states are some 150 MB (kept by Sources). An answer not whole (overpass_checked) asked again,
    then refused: never kept."""
    request = urllib.request.Request(
        OHM, data=urllib.parse.urlencode({"data": query}).encode(), headers={"User-Agent": "notosaurus-atlas"}
    )
    return asked(request, timeout=1200, waits=(30, 60, 120), check=overpass_checked)


def overpass_whole(query: str, date: str = OHM_DATE) -> bytes:
    """What OpenHistoricalMap answers `query` on `date`; the outlines of more than OHM_BATCH
    states asked a batch after the other, their elements put together in one answer."""
    states = re.fullmatch(r"rel\(id:([\d,]+)\);out geom;", query)
    ids = states[1].split(",") if states else []
    if len(ids) <= OHM_BATCH:
        return overpass(overpass_query(query, date))
    elements = []
    for start in range(0, len(ids), OHM_BATCH):
        batch = f"rel(id:{','.join(ids[start : start + OHM_BATCH])});out geom;"
        elements += json.loads(overpass(overpass_query(batch, date)))["elements"]
    return json.dumps({"elements": elements}, ensure_ascii=False).encode()


def on(tags: dict, day: str) -> bool:
    """Whether an OHM state was on `day` (its dates as OHM writes them: "1914", "1914-09")."""
    start, end = tags.get("start_date", ""), tags.get("end_date", "")
    return bool(start) and start[:10] <= day and (not end or end[:10] > day)


# OpenHistoricalMap is CC0 unless a feature says otherwise: its `license` or `source:license`
# tag (https://www.openhistoricalmap.org/copyright), its source's licence; OHM_LICENCES_FILE
# names each such source and its real licence, and the history package credits it
OHM_LICENCES_FILE = ROOT / "tools" / "atlas-ohm-licences.json"
OHM_LICENCE_TAGS = ("license", "source:license")
OHM_SOURCE_TAGS = ("source", "source:name", "source:geometry", "source:url", "attribution")


def ohm_licences() -> dict:
    """OHM_LICENCES_FILE: the spellings of CC0 (`cc0`), the sources credited (`sources`)."""
    return json.loads(OHM_LICENCES_FILE.read_text(encoding="utf-8"))


def ohm_ways_licensed_query(layers: dict[int, str]) -> str:
    """The Overpass query for the ways of the layers' states (their ids, `_asked_states`') that
    carry a licence tag: their tags only (a layer's geometry, `out geom`, gives no way's)."""
    ids = ",".join(sorted({i for asked in layers.values() for i in asked.split(",") if i}, key=int))
    found = "".join(f'way(r.s)["{tag}"];' for tag in OHM_LICENCE_TAGS)
    return f"rel(id:{ids})->.s;({found});out tags;"


def ohm_credits(ways: dict, known: dict, *layers: dict) -> list[tuple[str, str]]:
    """The licences and credits the layers' data owes (OHM_LICENCES_FILE's sources, by their
    licence, then credit): each state and each way of theirs with a licence tag, its source
    found by its source tags (that source's licence, whatever its tag says: HDX's COD-AB tagged
    CC0 are CC BY-IGO); of no source known, its tag CC0 (OHM's own); else the build stops,
    saying which (its source credited in OHM_LICENCES_FILE first)."""
    cc0 = {c.casefold() for c in known["cc0"]}
    used, unknown = set(), []
    for data in (*layers, ways):
        for element in data["elements"]:
            tags = element.get("tags", {})
            value = next((tags[t] for t in OHM_LICENCE_TAGS if t in tags), None)
            if value is None:
                continue
            said = [tags[t] for t in OHM_SOURCE_TAGS if t in tags]
            source = next((s for s in known["sources"] if any(m in v for m in s["match"] for v in said)), None)
            if source is not None:
                used.add((source["licence"], source["credit"]))
            elif value.strip().casefold() not in cc0:
                name = tags.get("name:en") or tags.get("name")
                said_of = f" (source {said[0]!r})" if said else ""
                unknown.append(f"{element['type']} {element['id']}{f' {name!r}' if name else ''}: {value}{said_of}")
    if unknown:
        raise ValueError(
            "OpenHistoricalMap data under a licence of its own and of no source credited"
            " (tools/atlas-ohm-licences.json): " + "; ".join(sorted(set(unknown)))
        )
    return sorted(used)


def check_ohm_credited(used: list[tuple[str, str]]) -> None:
    """The history package owning what its data owes: each licence in its typst.toml, its text
    shipped (LICENSE-<id>, in SHIPPED), each credit in its NOTICE; else the build stops."""
    package = PACKAGES[PAST]
    notice = (package / "NOTICE").read_text(encoding="utf-8")
    declared = tomllib.loads(TOMLS[PAST])["package"]["license"].split(" AND ")
    lacking = [f"{licence}: in typst.toml's license" for licence in {u[0] for u in used} if licence not in declared]
    lacking += [
        f"LICENSE-{licence}: shipped"
        for licence in {u[0] for u in used}
        if not (package / f"LICENSE-{licence}").is_file() or f"LICENSE-{licence}" not in SHIPPED[PAST]
    ]
    lacking += [f"{credit!r}: in NOTICE" for _, credit in used if credit not in " ".join(notice.split())]
    if lacking:
        raise SystemExit("notosaurus-atlas-history doesn't credit what its data owes: " + "; ".join(lacking))


def ohm_tags(relation: dict) -> dict:
    """An OHM state's tags, its Wikidata item its own (ITEM_OF)."""
    tags, item = relation["tags"], ITEM_OF.get(relation.get("id", 0))
    return {**tags, "wikidata": item} if item else tags


def ohm_shapes(data: dict) -> list[tuple[dict, object]]:
    """Each OHM state's tags and shape: its outer ways' polygons, its inner ones taken away,
    simplified to a tenth of what the atlas keeps."""
    found = []
    for relation in data["elements"]:
        lines: dict[str, list] = {"outer": [], "inner": []}
        for member in relation.get("members", []):
            if member["type"] == "way" and len(member.get("geometry") or []) >= 2:
                points = [(p["lon"], p["lat"]) for p in member["geometry"]]
                lines["inner" if member.get("role") == "inner" else "outer"].append(shapely.LineString(points))
        outer, inner = (shapely.union_all(list(polygonize(shapely.union_all(ls)))) for ls in lines.values())
        made = shapely.make_valid(outer.difference(inner) if not inner.is_empty else outer)
        made = shapely.make_valid(made.simplify(TOLERANCE / 10))
        if not made.is_empty:
            found.append((ohm_tags(relation), made))
    return found


def wikidata_items(folder: Path | None, refresh: bool, ids: set[str], titles: set[str]) -> dict:
    """The states' Wikidata items (by their Q-ids: their names in the page's languages,
    English, and the English names of what Wikidata says they were part of and the country
    they were in) and ITEMS' names (by their Wikipedia article), as BORDERS_FILE keeps them;
    the missing ones asked (all of them when `refresh`), then kept."""
    kept = {} if refresh or not BORDERS_FILE.is_file() else json.loads(BORDERS_FILE.read_text(encoding="utf-8"))
    items, articles = kept.get("items", {}), kept.get("articles", {})
    # (each one's name in each of the page's languages: an item's "l", an article's "languages";
    # one kept before without them: those asked alone, the rest kept as it was)
    languages = kept.get("languages", {})
    complete = all("l" in items[q] and ("until" in items[q] or not items[q].get("part")) for q in ids & set(items))
    complete = complete and titles <= set(languages)
    if set(items) == ids and set(articles) == titles and complete:
        return {"items": items, "articles": articles, "languages": languages}
    items, articles = {q: items[q] for q in ids & set(items)}, {t: articles[t] for t in titles & set(articles)}
    languages = {t: languages[t] for t in titles & set(languages)}

    def entities(asked: list[str], props: str, name: str) -> dict:
        found = {}
        for start in range(0, len(asked), 45):  # the API's most per call: 50
            query = urllib.parse.urlencode(
                {
                    "action": "wbgetentities",
                    "ids": "|".join(asked[start : start + 45]),
                    "props": props,
                    "languages": "fr|en|de|es|it|pt|pt-br",
                    "format": "json",
                }
            )
            found |= download(f"{name}-{start}.json", folder, f"{WIKIDATA}?{query}").get("entities", {})
        return found

    def labels(entity: dict) -> list[str]:
        said = entity.get("labels", {})
        return list(
            dict.fromkeys(said[lang]["value"] for lang in ("fr", "en", "de", "es", "it", "pt-br", "pt") if lang in said)
        )

    def claimed(entity: dict, prop: str) -> list[str]:
        values = [c["mainsnak"].get("datavalue", {}).get("value", {}) for c in entity.get("claims", {}).get(prop, [])]
        return [v["id"] for v in values if isinstance(v, dict) and "id" in v]

    def ended(entity: dict, prop: str) -> dict[str, str]:
        """The day each of a property's values stopped being true (its "end time", P582), by
        their items: Algeria part of France until 1962-07-05."""
        found = {}
        for claim in entity.get("claims", {}).get(prop, []):
            value = claim["mainsnak"].get("datavalue", {}).get("value", {})
            ends = [q.get("datavalue", {}).get("value", {}) for q in claim.get("qualifiers", {}).get("P582", [])]
            days = [e["time"].lstrip("+")[:10] for e in ends if isinstance(e, dict) and "time" in e]
            if isinstance(value, dict) and "id" in value and days:
                found[value["id"]] = max(days)
        return found

    unlabelled = sorted(q for q in items if "l" not in items[q])
    got = entities(unlabelled, "labels", "wikidata-state-languages") if unlabelled else {}
    for q in unlabelled:
        items[q]["l"] = wikidata_languages(got.get(q, {}))
    # (the day each "part of" ended: one kept before without them, its claims asked alone, its
    # parts' names kept as they were)
    undated = sorted(q for q in items if items[q].get("part") and "until" not in items[q])
    claims = entities(undated, "claims", "wikidata-state-parts") if undated else {}
    parts_ended = {q: ended(claims.get(q, {}), "P361") for q in undated}
    part_names = entities(sorted({p for e in parts_ended.values() for p in e}), "labels", "wikidata-parts-ended")
    english_of = lambda p: part_names.get(p, {}).get("labels", {}).get("en", {}).get("value", "")  # noqa: E731
    for q in undated:
        dated = {english_of(p): day for p, day in parts_ended[q].items()}
        items[q]["until"] = {n: day for n, day in dated.items() if n in items[q]["part"]}
    asked = sorted(ids - set(items))
    found = entities(asked, "labels|claims", "wikidata-states") if asked else {}
    linked = sorted({q for e in found.values() for p in ("P361", "P17") for q in claimed(e, p)})
    linked_names = entities(linked, "labels", "wikidata-linked") if linked else {}

    def in_english(q: str) -> str:
        return linked_names.get(q, {}).get("labels", {}).get("en", {}).get("value", "")

    for q in asked:
        entity = found.get(q, {})
        items[q] = {
            "n": labels(entity),
            "l": wikidata_languages(entity),
            "en": entity.get("labels", {}).get("en", {}).get("value", ""),
            "part": [n for n in map(in_english, claimed(entity, "P361")) if n],
            "until": {in_english(p): day for p, day in ended(entity, "P361").items() if in_english(p)},
            "country": [n for n in map(in_english, claimed(entity, "P17")) if n and q not in claimed(entity, "P17")],
        }
    # ITEMS' articles: each one's item, past its redirect (Wikipedia's API)
    asked_titles = sorted(t for t in titles if t not in articles or t not in languages)
    for start in range(0, len(asked_titles), 45):
        batch = asked_titles[start : start + 45]
        query = urllib.parse.urlencode(
            {"action": "query", "prop": "pageprops", "ppprop": "wikibase_item", "redirects": 1}
            | {"titles": "|".join(batch), "format": "json"}
        )
        pages = download(f"wikipedia-borders-{start}.json", folder, f"{WIKIPEDIA}?{query}")["query"]
        moved = {r["from"]: r["to"] for r in pages.get("normalized", []) + pages.get("redirects", [])}
        of = {p["title"]: p["pageprops"]["wikibase_item"] for p in pages["pages"].values() if "pageprops" in p}
        named = entities(sorted(set(of.values())), "labels", f"wikidata-articles-{start}") if of else {}
        for title in batch:
            target = title
            while target in moved:
                target = moved[target]
            if title not in articles:
                articles[title] = labels(named.get(of.get(target, ""), {})) or [title]
            languages[title] = wikidata_languages(named.get(of.get(target, ""), {}))
    found = {"items": items, "articles": articles, "languages": languages}
    written(BORDERS_FILE, (json.dumps(found, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode())
    return found


def empire_of(name: str) -> int | None:
    """Which of EMPIRES a name says (a whole name, else a name's first word: « British »)."""
    for i, said in enumerate(EMPIRES):
        if name in said[:-1]:
            return i
    first = name.split(" ")[0]
    return next((i for i, said in enumerate(EMPIRES) if first == said[-1]), None)


def name_state(state: dict, year: int, named: dict, today: dict) -> dict:
    """A state's names (Wikidata's, OHM's, ALSO's, today's country's of the same name), the
    empire it is (EMPIRES) and what says the empire it belonged to ("said")."""
    tags = state.get("tags", {})
    until, instead = ITEMS.get(tags.get("wikidata", ""), (0, ""))
    item = named["items"].get(tags.get("wikidata", ""), {}) if year >= until else {}
    title = instead if year < until else ""
    own = str(item.get("en") or title or english(tags))
    said = item.get("n", []) if item else named["articles"].get(title, [])
    given = [bare(tags.get(f"name:{lang.lower()}", "")) for lang in LANGUAGES]
    given += [english(tags), bare(tags.get("name", ""))]
    also = ALSO.get(own, "").split("|")
    now = today.get(tags.get("wikidata", "-"), []) if year >= until else []  # (not Taiwan's for China's of 1942)
    all_names = [*said, *given, *also, *today.get(fold(own), []), *now]
    state["n"] = list(dict.fromkeys(n.strip() for n in all_names if n and n.strip()))
    # its name in each of the page's languages: Wikidata's, else OHM's own
    ohm = {lang.lower(): n for lang, n in zip(LANGUAGES, given, strict=False) if n}
    state["l"] = [item.get("l", {}) if item else named.get("languages", {}).get(title, {}), ohm]
    whole = [empire_of(n) for n in (own, english(tags)) if n and n in {m for e in EMPIRES for m in e[:-1]}]
    state["is"] = whole[0] if whole else None
    # who it belonged to: OHM's colony_of (unless it says it was a country, no colony: Kenya
    # in 1985), Wikidata's "part of", its name, Wikidata's "country" (never a state's of its
    # own: Wikidata's are often today's)
    sovereign = bool({tags.get("place"), tags.get("border_type")} & SOVEREIGN)
    free = tags.get("place") == "country" and tags.get("border_type") in (None, *SOVEREIGN)
    # (RULED's too: the Federation of Nigeria an "autonomous federation" until 1960, a country after)
    state["said"] = ["" if free else RULED.get(english(tags), ""), "" if free else tags.get("colony_of", "")]
    # (what it was part of on the layer's day: Algeria no longer France's in 1963)
    day = LAYERS[year][0] if year in LAYERS else ""
    parts = [p for p in item.get("part", []) if item.get("until", {}).get(p, "9999") >= day]
    state["said"] += [] if sovereign else parts
    state["said"] += [own, english(tags), *([] if sovereign else item.get("country", []))]
    # a dominion its empire's until the year it left it, no empire's after, whatever OHM's
    # colony_of says (Canada's until 1982, the Union of South Africa's until 1961)
    empire, until = DOMINIONS.get(tags.get("wikidata", ""), ("", 0))
    if empire:
        state["said"] = [empire, *state["said"]] if year <= until else []
    return state


def ruled_by(state: dict, present: set) -> int | None:
    """The empire (EMPIRES) a state belonged to, among those that are a state that year: the
    first its sources say ("said"), never the one it is."""
    for said in state.get("said", []):
        empire = empire_of(said) if said else None
        if empire is not None and empire != state["is"] and empire in present:
            return empire
    return None


def past_states(
    year: int,
    data: dict,
    named: dict,
    today: dict,
    nations: list,
    fills: list | None = None,
    fill_land: dict | None = None,
) -> dict:
    """A year's states, as the atlas's countries (their names, keys, frames and rings; "o" the
    state a colony belonged to): OHM's (`data`), one state each (its parts joined by their
    Wikidata item), a smaller one taken from a larger one it lies in (Manchukuo from China,
    a colony from the federation it was part of), cut to the land; a state's land far from its
    own on another of today's countries (a tenth of it at least), a land it ruled named as that country (Algeria,
    France's departments; Angola, Portugal's province); the land left to none, the states of
    FILLS_FILE (`fills`, made of `fill_land`: today's countries and divisions by their codes),
    or joined to OHM's that held it; the rest drawn, nameless.
    `nations`: today's countries' names and land (Natural Earth's). Three steps of the build
    (`past_found`, `past_filled`, `past_written`): a change to a stage makes it and those after it
    again, not those before."""
    found = past_found(year, data, named, today, nations)
    return past_written(year, past_filled(year, found, named, today, nations, fills, fill_land), nations)


def past_found(year: int, data: dict, named: dict, today: dict, nations: list) -> list[dict]:
    """A year's states (`past_states`) as OHM has them, named, a smaller one taken from a larger
    one, each one's lands far from its own found."""
    land = shapely.union_all([nation for _, nation in nations])
    nations_tree = shapely.STRtree([nation for _, nation in nations])
    states = taken_from_larger(ohm_states(year, data, named, today, land))
    far_lands(states, nations, nations_tree)
    return states


def past_filled(
    year: int,
    states: list[dict],
    named: dict,
    today: dict,
    nations: list,
    fills: list | None = None,
    fill_land: dict | None = None,
) -> list[dict]:
    """A year's states (`past_found`) with the land left to none filled, named as today's
    countries they are most of; that land left the last ("~")."""
    land = shapely.union_all([nation for _, nation in nations])
    nations_tree = shapely.STRtree([nation for _, nation in nations])
    left = filled(year, states, land, nations, named, today, fills, fill_land)
    named_as_today(states, nations, nations_tree)
    states.append({"key": "~", "n": [], "shape": left, "said": []})  # (the land no state was given)
    return states


def past_written(year: int, states: list[dict], nations: list) -> dict:
    """A year's states (`past_filled`) as the atlas's countries (`past_states`)."""
    nations_tree = shapely.STRtree([nation for _, nation in nations])
    return {"year": year, "countries": states_written(year, states, nations, nations_tree)}


def ohm_states(year: int, data: dict, named: dict, today: dict, land) -> list[dict]:
    """The states OHM has on LAYERS' day of `year` (`data`), one each (its parts joined by their
    Wikidata item), cut to the land and its coast's margin, less the land two claimed (DISPUTED),
    named (`name_state`)."""
    day = LAYERS[year][0]
    claimed = {"elements": [r for r in data["elements"] if r["id"] in DISPUTED and on(r["tags"], day)]}
    data = {"elements": [r for r in data["elements"] if r["id"] not in DISPUTED]}
    disputed = {tags["wikidata"]: made for tags, made in ohm_shapes(claimed)}  # (by the state OHM gives it)
    by_key: dict[str, list] = defaultdict(list)
    for tags, made in ohm_shapes(data):
        if on(tags, day):
            by_key[tags.get("wikidata") or english(tags)].append((tags, made))
    coast = land.buffer(0.1)  # (OHM's states reach into the sea, some: their waters)
    states = []
    for key, found in by_key.items():
        tags = max(found, key=lambda f: f[1].area)[0]
        made = shapely.make_valid(shapely.union_all([m for _, m in found]).intersection(coast))
        if key in disputed:  # (from it alone: the Comanches' land there stays theirs)
            made = shapely.make_valid(made.difference(disputed[key]))
        if not made.is_empty:
            states.append({"key": key, "tags": tags, "shape": made, "size": made.area})
    for state in states:
        name_state(state, year, named, today)
    return states


def taken_from_larger(states: list[dict]) -> list[dict]:
    """The states, each less the smaller ones lying in it (`past_states`), those left too small
    left out."""
    # a state lying in a larger one taken from it (Manchukuo from China), unless both are the
    # same empire's lands: a colony in the federation it belonged to (Upper Senegal and Niger,
    # Mauritania in French West Africa) leaves the federation whole
    present = {s["is"] for s in states if s["is"] is not None}
    empires = [ruled_by(s, present) for s in states]
    tree = shapely.STRtree([s["shape"] for s in states])
    for n, state in enumerate(states):
        inside = [
            states[i]["shape"]
            for i in tree.query(state["shape"])
            if states[i]["size"] < state["size"] and (empires[i] is None or empires[i] != empires[n])
        ]
        if inside:
            state["shape"] = shapely.make_valid(state["shape"].difference(shapely.union_all(inside)))
    return [s for s in states if s["shape"].area > max(SMALLEST, s["size"] / 50)]


def by_land(piece, core, nations: list) -> bool:
    """Whether a land and its state's largest part lie on one land of today's countries', no sea between."""
    lands = parts(shapely.union_all([nation for _, nation in nations]))
    return any(land.intersects(piece) and land.intersects(core) for land in lands if land.geom_type == "Polygon")


def far_lands(states: list[dict], nations: list, nations_tree) -> None:
    """Each state's land far from its own on another of today's countries, a state of its own
    added to `states` (`past_states`), taken from the state's."""
    # a state's land far from its own (beyond FAR of its largest part) on another of today's countries
    for i, state in enumerate(list(states)):
        pieces = [g for g in parts(state["shape"]) if g.geom_type == "Polygon"]
        if len(pieces) < 2 or not state["n"]:
            continue
        # its home: the country of today it is named as (France, not Algeria, larger), else
        # the one under its largest part
        keys = {fold(n) for n in state["n"]}
        largest = max(pieces, key=lambda g: g.area)
        home = next(
            (n for n, (now, _) in enumerate(nations) if keys & {fold(m) for m in now}),
            max(nations_tree.query(largest), key=lambda n: nations[n][1].intersection(largest).area, default=0),
        )
        # (its largest part there: metropolitan France, not Algeria; Prussia's core, its Rhineland near)
        mainland = [g for g in pieces if g.intersects(nations[home][1])]
        if not mainland:
            continue
        core = max(mainland, key=lambda g: g.area)
        far = [g for g in pieces if g.distance(core) > FAR]
        if not far:
            continue
        # each far part on the country of today most of it lies on (Spanish Sahara's on Western
        # Sahara, not on the cape of Morocco it reaches)
        on_nation: dict[int, list] = defaultdict(list)
        for g in far:
            # (the smallest of those holding most of it: Natural Earth's Morocco holds Western Sahara;
            # most of its land, not of the piece: OHM's Korea, a little sea and its islands in it,
            # half North Korea's land at 1:10m, its piece beyond)
            shares = {n: nations[n][1].intersection(g).area for n in nations_tree.query(g)}
            land_under = sum(shares.values())
            holding = [n for n, a in shares.items() if land_under and a >= land_under / 2]
            best = min(holding, key=lambda n: nations[n][1].area, default=home)
            if best != home:
                on_nation[best].append(g)
        for n, found in on_nation.items():
            names_now, nation = nations[n]
            piece = shapely.make_valid(shapely.union_all(found))
            if piece.area >= max(nation.area / 10, SMALLEST):  # (1880's Algeria: its coast)
                # (named so unless another state goes by that name, or lies on that country and
                # holds a tenth of it: Indonesia beside Dutch New Guinea, Morocco's French
                # protectorate beside Spain's lands)
                # (its usual names: Taiwan's « Republic of China » was China's in 1942)
                taken = any(set(names_now[:2]) & set(other["n"]) for other in states if "tags" in other)
                more = any(
                    2 * (there := other["shape"].intersection(nation).area) >= other["shape"].area
                    and there >= nation.area / 10
                    for other in states
                    if other is not state and other["n"]
                )
                whole = [w for n, w in WHOLE.items() if n in names_now]
                land_names = [] if taken or more else [*whole[0].split("|"), *names_now] if whole else names_now
                if not land_names and piece.distance(core) <= NEAR and by_land(piece, core, nations):
                    continue
                states.append({"key": f"{state['key']}-{n}", "n": land_names, "shape": piece, "of": i, "said": []})
                state["shape"] = shapely.make_valid(state["shape"].difference(piece))


def filled(
    year: int,
    states: list[dict],
    land,
    nations: list,
    named: dict,
    today: dict,
    fills: list | None,
    fill_land: dict | None,
):
    """The land left to none by `states`, less FILLS_FILE's (`fills`, made of `fill_land`):
    each a state added to `states`, or joined to OHM's that held it (`past_states`)."""
    # the land left to none: FILLS_FILE's states, or OHM's they were part of
    left = land.difference(shapely.union_all([s["shape"] for s in states]))
    # the states OHM lacks, from FILLS_FILE, and the land it left out of its own states: each
    # only on the land it leaves to none
    empty = []

    def ohm_state(asked: str) -> dict:  # (by its Wikidata item or its English name)
        for s in states:
            if "tags" in s and (asked in (s["tags"].get("wikidata"), english(s["tags"])) or asked in s["n"]):
                return s
        raise ValueError(f"{year}: OHM has no state {asked} to join land to or take it from ({FILLS_FILE.name})")

    for fill in fills or []:
        land = shapely.union_all([fill_land[code] for code in fill["land"]])
        if "within" in fill:  # (west, south, east, north: a part of a division)
            land = land.intersection(shapely.box(*fill["within"]))
        holder = ohm_state(fill["from"]) if "from" in fill else None
        free = shapely.make_valid(left.union(holder["shape"])) if holder else left
        made = polygonal(shapely.make_valid(land.intersection(free)))
        said = fill.get("en") or fill["join"]
        if made.area < SMALLEST:
            empty.append(said)
            continue
        left = shapely.make_valid(left.difference(made))
        if holder:
            holder["shape"] = shapely.make_valid(holder["shape"].difference(made))
        if "join" in fill:
            joined = ohm_state(fill["join"])
            joined["shape"] = shapely.make_valid(joined["shape"].union(made))
            continue
        tags = {"wikidata": fill["item"], "name:en": fill["en"], "place": "country"}
        if fill.get("ruler"):
            tags |= {"colony_of": fill["ruler"], "place": "territory"}
        approximate = fill.get("approximate", False)
        state = {"key": f"fill-{fill['item']}", "tags": tags, "shape": made, "approximate": approximate}
        states.append(name_state(state, year, named, today))
    if empty:
        raise ValueError(f"{year}: no land OHM leaves to none for {', '.join(empty)} ({FILLS_FILE.name}): OHM has it?")
    # (what is still left to none, by today's country: a gap to fill, or land no state held;
    # each country with the parts of it near it only, not the whole world's: a minute and a half)
    pieces = np.array(parts(left), dtype=object)
    pieces_tree = shapely.STRtree(pieces)
    gaps = sorted(
        (
            (float(shapely.area(shapely.intersection(pieces[pieces_tree.query(nation)], nation)).sum()), names[0])
            for names, nation in nations
            if names
        ),
        reverse=True,
    )
    said = [f"{name} {area:.1f}" for area, name in gaps if area >= 0.5]
    print(f"  {year}: land left to none (square degrees): {', '.join(said) or 'none'}")
    return left


def named_as_today(states: list[dict], nations: list, nations_tree) -> None:
    """Each state that is most of a country of today named as it too (`past_states`)."""
    # a state that is most of a country of today, and that country most of it, named as it too
    # (« Hongrie » the kingdom of Hungary of 1942, « Éthiopie » the Ethiopian Empire), unless
    # another state goes by that name
    for state in states:
        for n in nations_tree.query(state["shape"]) if state["n"] else []:
            names_now, nation = nations[n]
            common = state["shape"].intersection(nation).area
            mostly = common >= 0.7 * nation.area and nation.area >= 0.5 * state["shape"].area
            if mostly and not any(set(names_now) & set(other["n"]) for other in states if other is not state):
                state["n"] = list(dict.fromkeys([*state["n"], *names_now]))


def states_written(year: int, states: list[dict], nations: list, nations_tree) -> dict:
    """The year's states as the atlas's countries, by code (`past_states`): cut to today's land,
    simplified together, an approximate state's approximate part marked."""
    for state in states:
        state.setdefault("is", None)
    order = sorted(range(len(states)), key=lambda i: states[i]["key"])
    codes = {i: f"{year}-{n}" for n, i in enumerate(order)}
    rulers: dict[int, int] = {}
    for i, state in enumerate(states):  # each empire's state: its largest
        larger = state["is"] not in rulers or states[rulers[state["is"]]]["shape"].area < state["shape"].area
        if state["is"] is not None and larger:
            rulers[state["is"]] = i

    # (an approximate state's approximate part: the borders it shares with the land left to none
    # or with another approximate state, made of today's divisions; never its coast, nor a border
    # of a state known: drawn whole)
    # (their polygons, `polygonal`: the land left to none may hold lines a difference left, a
    # collection whose boundary is none)
    # (the land left to none without its slivers: the strip a division's coast, at 1:10m, leaves
    # along the land's, at 1:50m, is no border)
    guessing = [
        polygonal(s["shape"].buffer(-SLIVER).buffer(SLIVER) if s["key"] == "~" else s["shape"])
        for s in states
        if s.get("approximate") or s["key"] == "~"
    ]
    guessing_tree = shapely.STRtree(guessing)
    boundaries = [g.boundary for g in guessing]

    def approximate_part(shape):
        # (the others' borders only around it, cut to its frame and a degree more: a border
        # farther than APPROXIMATE_NEAR shares none of its own, and the land left to none's
        # across the whole world, joined and buffered for each state, took a minute)
        x0, y0, x1, y1 = shape.bounds
        frame = (x0 - 1, y0 - 1, x1 + 1, y1 + 1)
        near = [
            shapely.clip_by_rect(boundaries[j], *frame)
            for j in guessing_tree.query(shape)
            if not guessing[j].equals(shape)
        ]
        near = [b for b in near if b is not None and not b.is_empty]
        shared = shape.boundary.intersection(shapely.union_all(near).buffer(APPROXIMATE_NEAR)) if near else None
        return shapely.line_merge(shared) if shared is not None and not shared.is_empty else shapely.LineString()

    # Each state cut to today's land, exactly: OHM's states reach into the sea, their waters, and
    # the coast's margin they were cut to (`ohm_states`, to find what each holds) is no coast (Corsica's
    # and Sardinia's, 11 km each, joined across the Strait of Bonifacio). Then the year's states
    # simplified together, as today's countries are: a border two share one line (each simplified
    # alone, two neighbours drew theirs a little apart where it meets the coast: Menton's)
    def on_land(state):
        near = [nations[n][1] for n in nations_tree.query(state["shape"])]
        cut = shapely.make_valid(state["shape"].intersection(shapely.union_all(near))) if near else state["shape"]
        return polygonal(cut)  # (no line left of a difference)

    flats = {i: on_land(states[i]) for i in order}
    drawn = [i for i in order if not flats[i].is_empty]
    flat = [flats[i] for i in drawn]
    together = dict(zip(drawn, finer_enclaves(flat, simplified_together(flat, TOLERANCE)), strict=True))
    # (each state's neighbours, simplified with it: a tiny part it shares a border with them by
    # is an exclave, kept)
    together_tree = shapely.STRtree([together[i] for i in drawn])
    edges = [together[i].boundary for i in drawn]  # (their borders, for the exclaves' test)
    countries = {}
    for i in order:
        state = states[i]
        flat = together.get(i, shapely.MultiPolygon())
        near = [edges[j] for j in together_tree.query(flat) if drawn[j] != i] if not flat.is_empty else []
        rings = (
            outline(
                json.loads(shapely.to_geojson(flat)),
                simplified_already=True,
                neighbours=near,
                one_piece=bool(state["n"]),
            )
            if not flat.is_empty
            else []
        )
        if not rings:
            continue
        shapes = ring_shapes(rings)
        polygons_drawn = [g for s in shapes for g in parts(s) if g.geom_type == "Polygon"]
        (x0, y0, x1, y1) = box(rings)
        at = [(x0 + x1) // 2, (y0 + y1) // 2]  # (a sliver no polygon is left of: its frame's middle)
        if polygons_drawn:
            inmost = polylabel(max(polygons_drawn, key=lambda g: g.area), tolerance=0.05)
            at = [round(inmost.x * SCALE), round(inmost.y * SCALE)]
        entry = {
            "n": list(state["n"]),
            "at": at,
            # (Wikidata's "Austria–Hungary" found as "Austria-Hungary" too)
            "k": sorted({fold(n) for n in state["n"]} | {fold(n.replace("–", "-")) for n in state["n"]}),
            "b": box(rings),
            "f": box(main_rings(rings)),
            "r": rings,
        }
        if "of" in state:
            entry["o"] = codes[state["of"]]
        if state.get("approximate"):  # (its borders made of today's divisions: the map dashes them)
            entry["a"] = 1
            guessed = approximate_part(polygonal(state["shape"]))
            lines = [g for g in parts(guessed) if g.geom_type == "LineString" and g.length >= APPROXIMATE_NEAR]
            entry["l"] = [
                [[round(x * SCALE), round(y * SCALE)] for x, y in line.simplify(TOLERANCE).coords] for line in lines
            ]
        empire = None if "of" in state else ruled_by(state, set(rulers))
        if empire is not None and rulers[empire] != i:
            entry["o"] = codes[rulers[empire]]
        countries[codes[i]] = tagged(entry, *state.get("l", []))
    return countries
