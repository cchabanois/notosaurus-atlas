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
islands), waters.cbor (oceans, seas, gulfs, straits, lakes: their short names too), regions/<country code>.cbor
(its first-level divisions, and the groups Natural Earth gives them: France's régions), ways.cbor
(the sea ways a map's routes go by, made from the countries' outlines: seaways; with the
ports, the capes and the canals routes and flows pass).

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
another), by what it reads (the sources' bytes, the steps' results before it, the lists kept
in tools/) and its code (its function's, every helper's of this file it reaches, the values of
the constants they read): a build redoes only the steps whose code or data changed, and writes
the archive a whole build would, byte for byte. A whole build takes some 12 minutes (a past
year's states nearly a minute each); lib.typ alone changed, 5 seconds; a list of names, the
steps reading it (RIVER_NAMES: 7 seconds). --no-cache: every step made, nothing kept. The
folder can be deleted at any time; it grows with each version of a step (some 20 MB a build).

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
tools/atlas-passages.json, committed: the same atlas whatever day it is made; Wikidata is asked
only for what the tools/atlas-*.json files lack (HISTORY or PASSAGES changed, a region, a river,
a state added), all of it again with --refresh-history, which writes those files again.

Needs shapely (requirements.txt): regions simplified together, their borders shared (and stored
once, in arcs: arced); cbor2: the data files written in CBOR, which Typst reads (cbor), lighter
than JSON.
"""

import gzip
import hashlib
import http.client
import io
import json
import math
import os
import re
import sys
import tarfile
import threading
import time
import tomllib
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

import cbor2
import numpy as np
import shapely
import shapely.affinity
from atlas_cache import Cache, Node, Step
from atlas_sources import Release
from shapely.geometry import shape
from shapely.ops import polygonize, polylabel

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist"
# The two packages, one build: the present (today's countries, cities, regions, rivers, reliefs,
# waters, sea ways) and the past (the borders of past years, a map giving them to the present's).
# Each folder's typst.toml shipped as it is, its name and version the archive's; one version
# for both (the past's lib.typ imports the present's at it)
PRESENT, PAST = "notosaurus-atlas", "notosaurus-atlas-history"
PACKAGES = {name: ROOT / "packages" / name for name in (PRESENT, PAST)}
TOMLS = {name: (folder / "typst.toml").read_text(encoding="utf-8") for name, folder in PACKAGES.items()}
VERSION = tomllib.loads(TOMLS[PRESENT])["package"]["version"]
SOURCE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/"
# The countries: 1:50m's list (which, their names and codes), 1:10m's shapes (finer_countries),
# the same scale as the regions, lakes and rivers drawn with them
COUNTRIES = "ne_50m_admin_0_countries.geojson"
COUNTRIES_10M = "ne_10m_admin_0_countries.geojson"
SHARE_HELD = 0.25  # a 1:10m unit 1:50m lacks goes to the country holding this much of it there
PLACES = "ne_10m_populated_places.geojson"  # 1:10m: the cities, their names in many languages
RIVERS = "ne_10m_rivers_lake_centerlines.geojson"  # the world's rivers, their names in English only
RIVERS_EUROPE = "ne_10m_rivers_europe.geojson"  # Europe's smaller ones (the Saône, the Somme), named in many languages
# North America's and Australia's (the Milk, the Cimarron, the Murrumbidgee, the Darling's
# tributaries: none in the world's), each river of a name the world's lack; North America's
# only from REGIONAL_LEAST km long (it has every fork: "Elm Fk. Trinity")
RIVERS_NORTH_AMERICA = "ne_10m_rivers_north_america.geojson"
RIVERS_AUSTRALIA = "ne_10m_rivers_australia.geojson"
REGIONAL_LEAST = 200  # km
REGIONAL_SAME = 2  # degrees: a regional river this near the world's of its name is that one
REGIONAL_KINDS = ("River", "River (Intermittent)", "Lake Centerline")
RELIEFS = "ne_10m_geography_regions_polys.geojson"  # mountains, deserts, plains, peninsulas…
WATERS = "ne_10m_geography_marine_polys.geojson"  # oceans, seas, gulfs, straits: French and English names
LAKES = "ne_50m_lakes.geojson"
# The reservoirs and lakes the 1:50m leaves out (the Volga's, the Tagus's): a river's Lake
# Centerline drawn where no lake is, so a lake it crosses is drawn, or its line runs on
LAKES_10M = "ne_10m_lakes.geojson"
LAKE_LEAST = 100  # km²: a 1:10m lake this large or more drawn too (smaller: its river's line goes on)
LAKE_SAME = 0.5  # a 1:10m lake this much within the 1:50m ones is one of them
RESERVOIRS_FILE = ROOT / "tools" / "atlas-reservoirs.json"  # what Wikidata gave for the reservoirs, kept
# A reservoir Wikidata calls a lake and nothing made (a natural lake a dam raised: Imandra,
# Manapouri, Pukaki): never dated, drawn on every map. Natural: lake, group of lakes; made:
# reservoir, artificial lake, dam, hydroelectric power station
NATURAL_LAKES = {"Q23397", "Q5398426"}
MADE_LAKES = {"Q131681", "Q3253281", "Q12323", "Q15911738"}
REGIONS = "ne_10m_admin_1_states_provinces.geojson"  # each country's first-level divisions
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
LANGUAGES = ("FR", "EN", "DE", "ES", "IT", "PT")  # the page's languages
# Countries' usual names (Unicode CLDR: "Chine", "Stati Uniti", "Vietnã"; Natural Earth's are
# sometimes the official ones, "République populaire de Chine"), Brazil's Portuguese as CLDR's pt
CLDR = "https://cdn.jsdelivr.net/npm/cldr-localenames-full@46.0.0/main/{}/territories.json"
CLDR_LANGUAGES = ("fr", "en", "de", "es", "it", "pt")
CLDR_LICENCE = "https://cdn.jsdelivr.net/npm/cldr-localenames-full@46.0.0/LICENSE"  # shipped with them, as it asks
# The places of history lessons Natural Earth lacks or names otherwise (Aix-la-Chapelle,
# Cordoue, Lutèce, Constantinople, Troie): from Wikidata (CC0), each by its English Wikipedia
# article (never ambiguous), its names in the page's languages and its coordinates there, plus
# names Wikidata lacks; preferred among places of the same name when no country tells them apart
WIKIDATA = "https://www.wikidata.org/w/api.php"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
HISTORY_FILE = ROOT / "tools" / "atlas-history.json"  # what Wikidata gave for HISTORY, kept
HISTORY = [
    # Antiquity
    *[(t, ()) for t in ("Ur", "Uruk", "Babylon", "Nineveh", "Memphis, Egypt", "Thebes, Egypt", "Giza", "Jericho")],
    *[
        (t, ())
        for t in ("Byblos", "Tyre, Lebanon", "Sidon", "Persepolis", "Troy", "Athens", "Sparta", "Olympia, Greece")
    ],
    *[(t, ()) for t in ("Delphi", "Marathon, Greece", "Alexandria", "Carthage", "Pompeii", "Ostia Antica")],
    *[(t, ()) for t in ("Alesia (city)", "Lutetia", "Lugdunum", "Massalia", "Bibracte", "Gergovia", "Antioch")],
    ("Ancient Corinth", ("Corinthe", "Corinth", "Korinth", "Corinto")),
    *[(t, ()) for t in ("Constantinople", "Byzantium", "Ctesiphon", "Chang'an", "Luoyang", "Pataliputra")],
    *[(t, ()) for t in ("Ephesus", "Dunhuang", "Nazareth", "Bethlehem", "Tarsus, Mersin", "Philippi")],
    # The Middle Ages
    *[(t, ()) for t in ("Aachen", "Ravenna", "Córdoba, Spain", "Toledo, Spain", "Granada", "Kairouan", "Fez, Morocco")],
    *[(t, ()) for t in ("Venice", "Genoa", "Pisa", "Florence", "Bruges", "Ghent", "Lübeck", "Veliky Novgorod")],
    *[(t, ()) for t in ("Reims", "Chartres", "Cluny", "Avignon", "Poitiers", "Tours", "Orléans", "Bouvines")],
    *[(t, ()) for t in ("Crécy-en-Ponthieu", "Azincourt", "Rouen", "Troyes", "Saint-Denis, Seine-Saint-Denis")],
    *[(t, ()) for t in ("Carcassonne", "Aigues-Mortes", "Canterbury", "Hastings", "Santiago de Compostela")],
    *[(t, ()) for t in ("Timbuktu", "Samarkand", "Mecca")],
    # Modern times
    *[(t, ()) for t in ("Palos de la Frontera", "Cádiz", "Kozhikode", "Goa", "Malacca City", "Cusco", "Tenochtitlan")],
    *[(t, ()) for t in ("Santo Domingo", "Wittenberg", "Worms, Germany", "Augsburg", "Geneva", "Trento")],
    *[(t, ()) for t in ("La Rochelle", "Versailles, Yvelines", "Saint-Malo", "Quebec City", "Antwerp", "Edo")],
    # The 18th to 20th centuries
    *[(t, ()) for t in ("Valmy", "Varennes-en-Argonne", "Slavkov u Brna", "Waterloo, Belgium", "Sedan, Ardennes")],
    *[(t, ()) for t in ("Verdun", "Sarajevo", "Hiroshima", "Nagasaki", "Oradour-sur-Glane", "Vichy", "Yalta")],
    ("Điện Biên Phủ", ("Diên Biên Phu", "Dien Bien Phu", "Ðiện Biên Phủ", "Điện Biên Phủ")),
    *[(t, ()) for t in ("Nuremberg", "Potsdam", "Gettysburg, Pennsylvania")],
    # Sites of history that are no towns: the camps of the Shoah, the deportation's
    ("Auschwitz concentration camp", ("Auschwitz", "Auschwitz-Birkenau", "Birkenau", "Oświęcim")),
    ("Treblinka extermination camp", ("Treblinka",)),
    ("Sobibor extermination camp", ("Sobibor", "Sobibór")),
    ("Belzec extermination camp", ("Belzec", "Bełżec")),
    ("Chełmno extermination camp", ("Chelmno", "Chełmno", "Kulmhof")),
    ("Majdanek concentration camp", ("Majdanek", "Lublin-Majdanek")),
    ("Drancy internment camp", ("Drancy", "camp de Drancy")),
    ("Dachau concentration camp", ("Dachau",)),
    ("Buchenwald concentration camp", ("Buchenwald",)),
    ("Bergen-Belsen concentration camp", ("Bergen-Belsen",)),
    ("Ravensbrück concentration camp", ("Ravensbrück", "Ravensbruck")),
    ("Mauthausen concentration camp", ("Mauthausen", "Mauthausen-Gusen")),
    ("Natzweiler-Struthof concentration camp", ("Natzweiler-Struthof", "Struthof", "camp du Struthof")),
]
# The sea's passages (straits, channels, canals) a lesson names that Natural Earth lacks or
# names in two languages only: from Wikidata (CC0), each by its English Wikipedia article, its
# names in the page's languages and its point, plus names Wikidata lacks; one Natural Earth
# has (a name in common, its point in or by its area) given these names too, else a water of
# its own, at its point (waters.cbor: no area, drawn as a mark at any scale)
PASSAGES_FILE = ROOT / "tools" / "atlas-passages.json"  # what Wikidata gave for PASSAGES, kept
PASSAGES = [
    # Straits and channels: the seas' ways and their narrows
    ("Strait of Hormuz", ("détroit d'Hormuz",)),
    ("Bab al-Mandab Strait", ("Bab-el-Mandeb", "détroit de Bab-el-Mandeb", "Strait of Bab-el-Mandeb")),
    ("Strait of Gibraltar", ()),
    ("Strait of Malacca", ()),
    ("Strait of Dover", ("détroit du Pas-de-Calais", "Pas-de-Calais")),
    ("English Channel", ()),
    ("Bosporus", ("Bosphorus", "détroit du Bosphore")),
    ("Dardanelles", ()),
    ("Kerch Strait", ()),
    ("Strait of Messina", ()),
    ("Strait of Bonifacio", ("détroit de Bonifacio",)),
    ("Strait of Otranto", ()),
    ("Strait of Sicily", ()),
    *[(t, ()) for t in ("Øresund", "Great Belt", "Little Belt", "Fehmarn Belt", "Skagerrak", "Kattegat")],
    *[(t, ()) for t in ("North Channel (Great Britain and Ireland)", "St George's Channel")],
    *[(t, ()) for t in ("Bering Strait", "Strait of Magellan", "Drake Passage", "Beagle Channel", "Le Maire Strait")],
    *[(t, ()) for t in ("Straits of Florida", "Yucatán Channel", "Windward Passage", "Mona Passage", "Cabot Strait")],
    *[(t, ()) for t in ("Strait of Juan de Fuca", "Strait of Georgia", "Strait of Belle Isle", "Denmark Strait")],
    *[(t, ()) for t in ("Davis Strait", "Hudson Strait", "Straits of Tiran", "Mozambique Channel", "Palk Strait")],
    *[(t, ()) for t in ("Sunda Strait", "Lombok Strait", "Singapore Strait", "Makassar Strait", "Torres Strait")],
    *[(t, ()) for t in ("Taiwan Strait", "Luzon Strait", "Korea Strait", "Tsushima Strait", "Tsugaru Strait")],
    *[(t, ()) for t in ("La Pérouse Strait", "Strait of Tartary", "Bass Strait", "Cook Strait")],
    ("Lancaster Sound", ("détroit de Lancaster",)),  # (the North-West Passage's way in)
    # Canals: the ways ships go through the land
    *[(t, ()) for t in ("Suez Canal", "Panama Canal", "Kiel Canal", "Corinth Canal")],
]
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
# The borders of past years (a map's `year`): OpenHistoricalMap's states (CC0) as they were on
# each layer's day, as its database stood on OHM_DATE (the same atlas whatever day it is made).
# The land it leaves to no state: FILLS_FILE's. Their names from Wikidata (CC0), kept in
# BORDERS_FILE
OHM = "https://overpass-api.openhistoricalmap.org/api/interpreter"
OHM_DATE = "2026-11-01T00:00:00Z"
BORDERS_FILE = ROOT / "tools" / "atlas-borders.json"  # what Wikidata gave for the states, kept
# Each layer's land OHM leaves to no state is filled from FILLS_FILE: each state OHM lacks, by
# its Wikidata item (its names, CC0), made of
# today's countries (Natural Earth's ADM0_A3) or first-level divisions (their ISO 3166-2 codes),
# public domain, and kept to the land OHM leaves to none (OHM's borders never moved); its
# ruler, an EMPIRES name, when it was a colony; or that land joined to OHM's state that held it
# (`join`: its Wikidata item or English name, the Ottoman Empire's Libya); `within`, a box of a
# division's (west, south, east, north); `source`, what its borders and date were checked against;
# `approximate`, a state made of today's divisions (its borders theirs, not its own: dashed)
FILLS_FILE = ROOT / "tools" / "atlas-past-fills.json"
# Each layer: the day its borders are taken on, and the years it stands for; another year has none
LAYERS = {
    1815: ("1815-07-01", 1815, 1858),  # the Congress of Vienna's Europe
    1866: ("1866-01-01", 1859, 1870),  # Italy made, Germany not yet
    1880: ("1880-07-01", 1871, 1884),  # after Germany's unity, before Africa's partition
    1900: ("1900-07-01", 1885, 1913),  # Africa partitioned
    1914: ("1914-07-01", 1914, 1918),
    1925: ("1925-07-01", 1919, 1937),  # between the wars
    1938: ("1938-07-01", 1938, 1938),  # after the Anschluss, before Munich
    1942: ("1942-07-01", 1939, 1944),  # Europe under Germany, Asia under Japan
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
    1985: ("1985-07-01", 1979, 1991),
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
        "Second French Empire",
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
    "Turkey": TURKEY,
    "Empire of Japan": JAPAN,
    "Qing dynasty": CHINA + "|Empire chinois",
    "Republic of China (1912–1949)": CHINA,
    "Second Polish Republic": POLAND,
    "First Czechoslovak Republic": CZECHOSLOVAKIA,
    "Czechoslovak Socialist Republic": CZECHOSLOVAKIA,
    "Third Czechoslovak Republic": CZECHOSLOVAKIA,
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
CITIES = 15  # per country, the most populated, its capital too
NOTABLE = 3  # and the cities Natural Earth ranks this notable or more (Vladivostok), wherever they are
LARGE = 100_000  # and every city this populated or more (its urban area, POP_MAX: Bonn, Brest)
# and the capitals a school atlas names: each first-level division's (a région's, a state's, a
# province's: Rennes, Turku), and a country's other capitals Natural Earth marks (its official,
# legislative or former one: The Hague, Kyoto, Lagos)
CAPITALS = ("Admin-1 capital", "Admin-1 region capital", "Admin-0 capital alt")
TOLERANCE = 0.03  # degrees: a point closer than this to the line it would cut away goes
SMALLEST = 0.02  # square degrees: smaller islands left out, unless they are the country itself
SCALE = 100  # coordinates kept as integers, in hundredths of a degree (about 1 km)
NEAR = 3  # degrees: a country's rings this near its largest one are framed with it (Corsica, not the Canaries)
SLIVER = 0.03  # degrees: land left to none thinner than twice this, along a coast, is no state's border
APPROXIMATE_NEAR = 0.01  # degrees: an approximate state's outline this near another's, or no state's, is shared
FAR = 0.8  # degrees: a past state's land farther from its own, on another country, a land it ruled (Korea, Japan's)


def _letters() -> dict[str, str]:
    """Each lower-case Latin letter with a mark, as its plain letters ("é": "e", "œ": "oe"):
    the one table both folds use (this one, lib.typ's: given in atlas.cbor), Typst having no
    Unicode decomposition."""
    table = {"œ": "oe", "æ": "ae", "ß": "ss", "ø": "o", "ł": "l", "đ": "d", "ħ": "h", "ı": "i", "ŀ": "l"}
    for code in range(0xC0, 0x250):
        letter = chr(code)
        if letter != letter.lower() or letter in table:
            continue
        plain = unicodedata.normalize("NFKD", letter).encode("ascii", "ignore").decode()
        if plain and plain != letter:
            table[letter] = plain
    return table


LETTERS = _letters()


def fold(text: str) -> str:
    """A name as it is looked for (lib.typ's fold, the same): lower case, its marked letters
    plain (LETTERS), its hyphens, apostrophes and dots spaces, its spaces single."""
    plain = "".join(LETTERS.get(c, c) for c in text.lower())
    return re.sub(r"\s+", " ", re.sub(r"[-'’.]", " ", plain)).strip()


def simplified(points: list, tolerance: float) -> list:
    """Douglas-Peucker: the points a line keeps when those nearer than `tolerance` to the
    chord between its ends go (a ring's ends both kept)."""
    if len(points) < 3:
        return points
    (x0, y0), (x1, y1) = points[0], points[-1]
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    far, at = 0.0, 0
    for i, (x, y) in enumerate(points[1:-1], start=1):
        d = abs(dy * x - dx * y + x1 * y0 - y1 * x0) / length if length else math.hypot(x - x0, y - y0)
        if d > far:
            far, at = d, i
    if far <= tolerance:
        return [points[0], points[-1]]
    return simplified(points[: at + 1], tolerance)[:-1] + simplified(points[at:], tolerance)


def area(ring: list) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1], strict=True))) / 2


def outline(geometry: dict, simplified_already: bool = False, neighbours=None, one_piece: bool = True) -> list:
    """A country's outer rings, simplified (unless `simplified_already`: finer_countries' are,
    together), its tiny islands left out (all of them kept for an island country, its largest at
    least). A ring the simplification makes cross itself (Iceland's fjords at 1:10m) simplified
    again keeping its shape valid. A tiny part that shares a border with one of `neighbours` (the
    borders of the others it was simplified with) is no island: kept, an exclave (left out, a hole no
    one's: Schwarzburg-Rudolstadt's Frankenhausen in 1815). `one_piece`: its rings across the
    180th meridian brought to one side (`one_side`), as a place framed is; not a land no one
    holds, across the whole world, never framed (its European parts moved by 360°)."""
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    found = [polygon[0] for polygon in polygons if polygon and polygon[0]]
    rings = one_side(found) if one_piece else found
    if not rings:
        return []
    largest = max(area(r) for r in rings)
    kept = []
    # (a border with `neighbours` sought where the ring is, before one_side moves it by 360°: the
    # land left to none, across the whole world, its European parts moved)
    for ring, where in zip(rings, found, strict=True):
        if area(ring) < SMALLEST and area(ring) < largest and not borders(where, neighbours):
            continue
        if simplified_already:
            points = ring if ring[0] == ring[-1] else [*ring, ring[0]]
        else:
            # The ring split at its farthest point from its start: both halves simplified
            far = max(range(len(ring)), key=lambda i: math.hypot(ring[i][0] - ring[0][0], ring[i][1] - ring[0][1]))
            points = simplified(ring[: far + 1], TOLERANCE)[:-1] + simplified(ring[far:], TOLERANCE)
            if len(points) >= 4 and not shapely.Polygon(points).is_valid:
                kept_shape = shapely.Polygon(ring).simplify(TOLERANCE, preserve_topology=True)
                points = list(kept_shape.exterior.coords) if kept_shape.geom_type == "Polygon" else []
        if len(points) >= 4:
            # (on the grid, kept valid: a ring the rounding flattens, a few points to and fro, none)
            kept += [ints(r) for r in on_grid(shapely.Polygon(points))]
    return kept


def borders(ring: list, neighbours) -> bool:
    """Whether a ring (in degrees) shares a border with one of `neighbours` (the others'
    borders, their outlines' lines, or None): a line of theirs, not a point."""
    if not neighbours:
        return False
    polygon = shapely.Polygon(ring)
    # (each one's border alone, cut to a frame a little larger than the ring: their land
    # joined, all of it, filled small holes, a tiny part in one bordering none (Baarle-Hertog in
    # 1972), and took a minute, the land left to none's neighbours every state)
    x0, y0, x1, y1 = polygon.bounds
    frame = (x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1)
    near = [shapely.clip_by_rect(n, *frame) for n in neighbours if shapely.intersects(n, shapely.box(*frame))]
    return any(polygon.boundary.intersection(n).length > 0 for n in near)


def one_side(rings: list) -> list:
    """Rings across the 180th meridian (Russia's far east, the Aleutians, Fiji): the smaller
    side moved by 360° to the larger's, the place in one piece (its frame not the whole world)."""
    if rings and max(x for r in rings for x, _ in r) - min(x for r in rings for x, _ in r) > 300:
        east = sum(area(r) for r in rings if sum(x for x, _ in r) > 0)
        west = sum(area(r) for r in rings if sum(x for x, _ in r) < 0)
        move = (lambda x: x - 360) if east < west else (lambda x: x + 360)
        rings = [[[move(x), y] for x, y in r] if (sum(x for x, _ in r) > 0) == (east < west) else r for r in rings]
    return rings


def extent(geometry) -> tuple[float, float, float, float]:
    """A geometry's bounds (degrees) on one side of the 180th meridian (one_side's): Alaska's,
    its Aleutians west of -180°, not the whole world's width (shapely's bounds, -179° to 180°)."""
    rings = one_side([list(g.exterior.coords) for g in parts(geometry) if g.geom_type == "Polygon"])
    if not rings:
        return geometry.bounds
    xs = [x for r in rings for x, _ in r]
    ys = [y for r in rings for _, y in r]
    return (min(xs), min(ys), max(xs), max(ys))


def on_side(x: float, frame: list[int]) -> float:
    """A longitude (degrees) on its frame's side of the 180th meridian: moved by 360° when the
    frame lies across it on the other side (one_side's: the Bering Sea's frame west of -180°, a
    point of its part east of 180° moved there too); a point already within it, never."""
    (left, _, right, _) = frame
    if x * SCALE < left - 180 * SCALE:
        return x + 360
    if x * SCALE > right + 180 * SCALE:
        return x - 360
    return x


def box(rings: list) -> list[int]:
    xs = [x for ring in rings for x, _ in ring]
    ys = [y for ring in rings for _, y in ring]
    return [min(xs), min(ys), max(xs), max(ys)]


def main_rings(rings: list) -> list:
    """The rings a country's map frames: its largest and those near it (France with Corsica,
    not French Guiana nor Réunion)."""
    (x0, y0, x1, y1) = box([max(rings, key=area)])

    def gap(ring: list) -> int:  # how far its box is from the largest's, on either axis
        (a0, b0, a1, b1) = box([ring])
        return max(a0 - x1, x0 - a1, b0 - y1, y0 - b1, 0)

    return [r for r in rings if gap(r) <= NEAR * SCALE]


def names(properties: dict, own: str, *more: str) -> list[str]:
    """A place's names, the page's languages first (in LANGUAGES' order), its own, distinct."""
    found = [properties.get(f"NAME_{lang}") or properties.get(f"name_{lang.lower()}") or "" for lang in LANGUAGES]
    return list(dict.fromkeys(n.strip() for n in [*found, own, *more] if n and n.strip()))


def in_languages(properties: dict) -> dict[str, str]:
    """A Natural Earth feature's name in each of the page's languages, by language (fr, en…)."""
    found = {
        lang.lower(): properties.get(f"NAME_{lang}") or properties.get(f"name_{lang.lower()}") for lang in LANGUAGES
    }
    return {lang: name.strip() for lang, name in found.items() if name and name.strip()}


def wikidata_languages(entity: dict) -> dict[str, str]:
    """A Wikidata item's label in each of the page's languages (Brazil's Portuguese when
    Portugal's is missing), by language."""
    said = entity.get("labels", {})
    found = {lang: said[lang]["value"] for lang in CLDR_LANGUAGES if lang in said}
    if "pt" not in found and "pt-br" in said:
        found["pt"] = said["pt-br"]["value"]
    return found


def tagged(item: dict, *sources: dict) -> dict:
    """`item` with its name in each of the page's languages ("ln": an index in its names "n" for
    fr, en, de, es, it, pt; -1 when none), the first source that has one giving it (a name
    added to its names, and keys, when it lacks it): a map writes a place in its page's
    language. Nothing when no source has any."""
    chosen = [next((src[lang] for src in sources if src.get(lang)), "") for lang in CLDR_LANGUAGES]
    if not any(chosen):
        item.pop("ln", None)
        return item
    for name in chosen:
        if name and name not in item["n"]:
            item["n"].append(name)
            item["k"] = sorted(set(item["k"]) | {fold(name)})
    item["ln"] = [item["n"].index(name) if name else -1 for name in chosen]
    return item


def download(name: str, folder: Path | None = None, url: str | None = None) -> dict:
    """A JSON file, from `folder` when it has it (by that name), else from its URL (Natural
    Earth's, by default)."""
    return json.loads(fetch(name, folder, url))


def fetch(name: str, folder: Path | None = None, url: str | None = None) -> bytes:
    """A file's bytes, from `folder` when it has it (by that name), else from its URL (Natural
    Earth's, by default)."""
    if folder and (folder / name).is_file():
        return (folder / name).read_bytes()
    request = urllib.request.Request(url or SOURCE + name, headers={"User-Agent": "notosaurus-atlas (tools/atlas.py)"})
    return asked(request, timeout=120, waits=(10, 30, 60))


# What a server answers when it cannot answer now: asked again a little later (Wikipedia's and
# Wikidata's APIs say 429 when asked too often, Overpass 429 or 504 when its queue is full)
RETRIED = {408, 429, 500, 502, 503, 504}


def asked(request: urllib.request.Request, timeout: float, waits: tuple[float, ...], check=None) -> bytes:
    """A request's answer, asked again after each of `waits` (seconds) when the network fails
    (no connection, a timeout, an answer cut short), when the server is busy or failing
    (RETRIED), or when `check` refuses the answer (raising ValueError): the last failure raised
    after the last wait. Another HTTP error (404) at once."""
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
            if check is not None:
                check(raw)
            return raw
        except urllib.error.HTTPError as e:
            if e.code not in RETRIED or wait is None:
                raise
        except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError):
            if wait is None:
                raise
        print(f"{request.full_url[:80]}: failed, asked again in {wait} s", file=sys.stderr)
        time.sleep(wait)
    raise AssertionError("unreachable")


def usual_names(sources: "Sources | None" = None) -> dict[str, list[str]]:
    """Each country's usual names in the page's languages, by its two-letter code (CLDR):
    its short and variant ones too ("UK", "Birmanie"); the world's parts' by their M49 code
    ("030": Asie orientale)."""
    found: dict[str, list[str]] = defaultdict(list)
    for lang in CLDR_LANGUAGES:
        url = CLDR.format(lang)
        raw = (sources or Sources(None)).get(f"cldr-{lang}.json", url, lambda url=url: fetch("", None, url))
        data = json.loads(raw)
        for key, name in data["main"][lang]["localeDisplayNames"]["territories"].items():
            code = key.split("-alt-")[0]
            if (len(code) == 2 and code.isalpha()) or (len(code) == 3 and code.isdigit()):  # (M49's: "030")
                found[code].append(name)
                if key == code:  # (its name in that language, not a variant: "<code>@<lang>")
                    found[f"{code}@{lang}"] = [name]
    return found


def usual_in_languages(usual: dict, code: str) -> dict[str, str]:
    """A code's usual name (CLDR's) in each of the page's languages, by language."""
    return {lang: usual[f"{code}@{lang}"][0] for lang in CLDR_LANGUAGES if f"{code}@{lang}" in usual}


def history(folder: Path | None = None, refresh: bool = False) -> list[dict]:
    """HISTORY's places, as HISTORY_FILE keeps them; from Wikidata when `refresh` (then kept)."""
    return kept_places(HISTORY, HISTORY_FILE, "wikidata", folder, refresh)


def passages(folder: Path | None = None, refresh: bool = False) -> list[dict]:
    """PASSAGES' straits, channels and canals, as PASSAGES_FILE keeps them; from Wikidata when
    `refresh` (then kept)."""
    return kept_places(PASSAGES, PASSAGES_FILE, "wikidata-passages", folder, refresh)


def kept_places(listed: list, file: Path, prefix: str, folder: Path | None, refresh: bool) -> list[dict]:
    """A list's places (its articles' titles, their names Wikidata lacks), as `file` keeps
    them; from Wikidata when `refresh` (then kept); the places added to the list since, asked
    alone, the others kept as they were."""
    titles = [t for t, _ in listed]
    if not refresh:
        before = {p["title"]: p for p in json.loads(file.read_text(encoding="utf-8"))}
        # (a place kept without its name in each language: those asked alone, the rest kept as it was)
        unlabelled = [(t, more) for t, more in listed if t in before and "l" not in before[t]]
        if unlabelled:
            asked = wikidata_places(unlabelled, prefix + "-languages", None, missing_ok=True)
            for (t, _), found in zip(unlabelled, asked, strict=True):
                before[t]["l"] = found["l"] if found else {}
        new = [(t, more) for t, more in listed if t not in before]
        if not new and list(before) == titles:
            if unlabelled:
                kept = [{"title": t, "n": before[t]["n"], "l": before[t]["l"], "xy": before[t]["xy"]} for t in titles]
                written(file, (json.dumps(kept, ensure_ascii=False, indent=1) + "\n").encode())
            return [{"n": before[t]["n"], "l": before[t].get("l", {}), "xy": tuple(before[t]["xy"])} for t in titles]
        found = dict(zip([t for t, _ in new], wikidata_places(new, prefix + "-new", None) if new else [], strict=True))
        places = [
            found[t] if t in found else {"n": before[t]["n"], "l": before[t].get("l", {}), "xy": tuple(before[t]["xy"])}
            for t in titles
        ]
    else:
        places = wikidata_places(listed, prefix, folder)
    kept = [{"title": t, "n": p["n"], "l": p["l"], "xy": list(p["xy"])} for t, p in zip(titles, places, strict=True)]
    written(file, (json.dumps(kept, ensure_ascii=False, indent=1) + "\n").encode())
    return places


def wikidata_places(listed: list, prefix: str, folder: Path | None = None, missing_ok: bool = False) -> list:
    """A list's places from Wikidata: (names, (longitude, latitude)) each, the names it gives
    in the page's languages then the list's own."""
    titles = [t for t, _ in listed]
    entities: dict[str, dict] = {}
    for start in range(0, len(titles), 45):  # the API's most per call: 50
        batch = titles[start : start + 45]
        query = urllib.parse.urlencode(
            {
                "action": "wbgetentities",
                "sites": "enwiki",
                "titles": "|".join(batch),
                "props": "labels|claims|sitelinks",
                "languages": "fr|en|de|es|it|pt|pt-br",
                "sitefilter": "enwiki",
                "redirects": "yes",
                "format": "json",
            }
        )
        data = download(f"{prefix}-{start}.json", folder, f"{WIKIDATA}?{query}")
        for entity in data["entities"].values():
            if "missing" not in entity:
                entities[entity["sitelinks"]["enwiki"]["title"]] = entity
    places = []
    for title, more in listed:
        entity = entities.get(title)
        if entity is None and missing_ok:
            places.append(None)
            continue
        if entity is None:
            raise SystemExit(f"Wikidata has no place for the article {title!r}")
        point = entity["claims"]["P625"][0]["mainsnak"]["datavalue"]["value"]
        labels = [
            entity["labels"][lang]["value"]
            for lang in ("fr", "en", "de", "es", "it", "pt-br", "pt")
            if lang in entity["labels"]
        ]
        places.append(
            {
                "n": list(dict.fromkeys([*labels, *more])),
                "l": wikidata_languages(entity),
                "xy": (point["longitude"], point["latitude"]),
            }
        )
    return places


def written(path: Path, data: bytes) -> None:
    """A file written whole or not at all: aside (a name of this process's and thread's own),
    then renamed over it (a build stopped halfway, or two threads writing it, leave no half file)."""
    aside = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.part")
    try:
        aside.write_bytes(data)
        aside.replace(path)
    finally:
        aside.unlink(missing_ok=True)


def sources_folder() -> Path:
    """Where the sources are kept by default: the machine's cache, outside git."""
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "notosaurus-atlas-sources"


class Sources:
    """Where the sources' raw bytes are kept: a folder given (each by its name), the machine's
    sources folder (`keyed`: each under a key of what pins it, so that a pinned source is
    downloaded once), or none (each downloaded every time). Keyed, a source not kept is looked
    for in the repository's release `sources` (tools/atlas_sources.py) before its server is
    asked; `used`: each source a build read, kept or not, by its file (key/name) and pin.
    `release_only` (the CI's: RELEASE_ONLY): every source the release's, none asked of its
    server; one the release lacks stops the build, even kept on the machine (a CI's cache), to
    be published first (tools/atlas_sources.py publish)."""

    def __init__(
        self, folder: Path | None, keyed: bool = False, release: Release | None = None, release_only: bool = False
    ) -> None:
        self.folder, self.keyed, self.release, self.release_only = folder, keyed, release, release_only
        self.used: dict[str, dict] = {}

    def path(self, name: str, pin: str) -> Path | None:
        """Where the source is kept (none: nowhere), its use recorded (write_used): by its key
        (what pins it) and name, as the release indexes it, and where it lies when a folder
        given keeps it by name."""
        key = hashlib.sha256(pin.encode()).hexdigest()[:16]
        if self.folder is None:
            self.used[f"{key}/{name}"] = {"pin": pin}  # (kept nowhere: none to publish)
            return None
        if not self.keyed:
            self.used[f"{key}/{name}"] = {"pin": pin, "path": str(self.folder / name)}
            return self.folder / name
        self.used[f"{key}/{name}"] = {"pin": pin}
        return self.folder / key / name

    def get(self, name: str, pin: str, ask: Callable[[], bytes]) -> bytes:
        """A source's bytes: kept, else the sources' release's, else asked (downloaded) then
        kept, written aside then renamed."""
        if self.release_only and (self.release is None or not self.release.holds(name, pin)):
            raise ValueError(
                f"{name} ({pin[:120]}) is not in the sources' release, and this build asks no server"
                " (RELEASE_ONLY): publish it first, tools/atlas_sources.py publish after a build that read it"
            )
        path = self.path(name, pin)
        if path and path.is_file():
            return path.read_bytes()
        if path and self.release is not None:
            raw = self.release.get(name, pin)
            if raw is not None:
                return raw
        raw = ask()
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            written(path, raw)
        return raw

    def write_used(self, path: Path) -> None:
        """The sources a build read, for tools/atlas_sources.py publish: each by its file as the
        release indexes it (key/name), its pin, and its path when a folder given keeps it by
        name; written by every build (never a build of before's list left), "kept": false for
        one kept nowhere (--no-sources-cache)."""
        nowhere = {} if self.folder is not None else {"kept": False}
        used = [{"file": f, **e} | nowhere for f, e in sorted(self.used.items())]
        path.write_text(json.dumps(used, indent=1) + "\n", encoding="utf-8")


def overpass_query(query: str) -> str:
    """An Overpass query as OpenHistoricalMap is asked it: as its database stood on OHM_DATE."""
    return f'[out:json][timeout:900][date:"{OHM_DATE}"];{query}'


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


def on(tags: dict, day: str) -> bool:
    """Whether an OHM state was on `day` (its dates as OHM writes them: "1914", "1914-09")."""
    start, end = tags.get("start_date", ""), tags.get("end_date", "")
    return bool(start) and start[:10] <= day and (not end or end[:10] > day)


def bare(name: str) -> str:
    """A name without the years OHM writes after it: « Japan (1953-1968) »."""
    return re.sub(r"\s*\(\d{4}\s*[-–]\s*(\d{4})?\)$", "", name)


def english(tags: dict) -> str:
    return bare(tags.get("name:en") or tags.get("name") or "")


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
            found.append((relation["tags"], made))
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
    Wikidata item), cut to the land and its coast's margin, named (`name_state`)."""
    day = LAYERS[year][0]
    by_key: dict[str, list] = defaultdict(list)
    for tags, made in ohm_shapes(data):
        if on(tags, day):
            by_key[tags.get("wikidata") or english(tags)].append((tags, made))
    coast = land.buffer(0.1)  # (OHM's states reach into the sea, some: their waters)
    states = []
    for key, found in by_key.items():
        tags = max(found, key=lambda f: f[1].area)[0]
        made = shapely.make_valid(shapely.union_all([m for _, m in found]).intersection(coast))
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
    for fill in fills or []:
        land = shapely.union_all([fill_land[code] for code in fill["land"]])
        if "within" in fill:  # (west, south, east, north: a part of a division)
            land = land.intersection(shapely.box(*fill["within"]))
        made = polygonal(shapely.make_valid(land.intersection(left)))
        said = fill.get("en") or fill["join"]
        if made.area < SMALLEST:
            empty.append(said)
            continue
        left = shapely.make_valid(left.difference(made))
        if "join" in fill:  # (OHM's state, by its Wikidata item or its English name)
            ohm = [
                s
                for s in states
                if "tags" in s
                and (fill["join"] in (s["tags"].get("wikidata"), english(s["tags"])) or fill["join"] in s["n"])
            ]
            if not ohm:
                raise ValueError(f"{year}: OHM has no state {fill['join']} to join land to ({FILLS_FILE.name})")
            ohm[0]["shape"] = shapely.make_valid(ohm[0]["shape"].union(made))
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
    together = dict(zip(drawn, simplified_together([flats[i] for i in drawn], TOLERANCE), strict=True))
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


def finer_countries(coarse: dict, fine: dict) -> dict:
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
    simple = simplified_together([shapely.union_all(shapes[code]) for code in codes], TOLERANCE)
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
        # its capital, and its nations' (Edinburgh, Cardiff, Belfast: Natural Earth's "region capital")
        capitals = [p for p in found if p.get("ADM0CAP") == 1 or p.get("FEATURECLA") == "Admin-0 region capital"]
        # (a country none of whose towns Natural Earth marks its capital, South Sudan: the one it
        # classes so, Juba)
        if wikidata is None and not any(p.get("ADM0CAP") == 1 for p in found):
            found = [p | {"ADM0CAP": 1} if p.get("FEATURECLA") == "Admin-0 capital" else p for p in found]
            capitals = [p for p in found if p.get("ADM0CAP") == 1 or p.get("FEATURECLA") == "Admin-0 region capital"]
        notable = [p for p in found if (p.get("SCALERANK") or 99) <= NOTABLE]
        regional = [p for p in found if p.get("FEATURECLA") in CAPITALS or p.get("CAPIN")]
        large = [p for p in found if (p.get("POP_MAX") or 0) >= LARGE]
        chosen = list({id(p): p for p in capitals + found[:CITIES] + notable + regional + large}.values())
        for p in chosen:
            x, y = p["_xy"]
            x = on_side(x, out_countries[code]["b"])  # (on its country's side of the 180th meridian)
            all_names = names(p, p["NAME"])
            # (its Wikidata item a key too: "Q90", a city never mistaken)
            item = [fold(p["WIKIDATAID"])] if re.fullmatch(r"Q\d+", p.get("WIKIDATAID") or "") else []
            city = {
                "c": code,
                "n": all_names,
                "k": sorted({fold(n) for n in all_names} | set(item)),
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


# Rivers Natural Earth names in English or locally only, or in parts named apart (the
# Yangtze's upper course): Natural Earth's names of its parts, then its names in the page's
# languages (looked for, never shown: a label is the name the figure was given)
RIVER_NAMES = [
    (("Rhine", "Rhein", "Rhin", "Nederrijn"), ("Rhin", "Rhine", "Rhein", "Rin", "Reno")),
    (("Danube", "Donau"), ("Danube", "Donau", "Danubio", "Danúbio", "Duna", "Dunărea")),
    (("Thames",), ("Tamise", "Thames", "Themse", "Támesis", "Tamigi", "Tâmisa")),
    (
        (
            "Nile",
            "Albert Nile",
            "Victoria Nile",
            "Bahr el Jebel",
            "El Bahr el Abyad",
            "Rosetta Branch",
            "Damietta Branch",
        ),
        ("Nil", "Nile", "Nilo"),
    ),
    (("Abay", "El Bahr el Azraq"), ("Nil Bleu", "Blue Nile", "Blauer Nil", "Nilo Azul", "Nilo Azzurro")),
    (("Amazonas",), ("Amazone", "Amazon", "Amazonas", "Rio delle Amazzoni", "Rio Amazonas")),
    (
        ("Yangtze", "Chang Jiang", "Jinsha", "Tongtian"),
        (
            "Yangzi Jiang",
            "Yangzi",
            "Yangtsé",
            "Yangtze",
            "Jangtsekiang",
            "Yangtsé-Kiang",
            "Fleuve Bleu",
            "Fiume Azzurro",
        ),
    ),
    (
        ("Huang",),
        ("Fleuve Jaune", "Huang He", "Yellow River", "Gelber Fluss", "Río Amarillo", "Fiume Giallo", "Rio Amarelo"),
    ),
    (("Ganges",), ("Gange", "Ganges", "Ganga")),
    (("Mekong", "Lancang"), ("Mékong", "Mekong", "Mecong")),
    (("Dnepre", "Dnipro"), ("Dniepr", "Dnieper", "Dnipro", "Dnepr", "Dniéper", "Dnepr")),
    (("Vistula",), ("Vistule", "Vistula", "Weichsel", "Vístula", "Vistola", "Wisła")),
    (("Oder",), ("Oder", "Odra")),
    (("Elbe",), ("Elbe", "Elba", "Labe")),
    (("Tajo", "Tejo"), ("Tage", "Tagus", "Tajo", "Tejo", "Tago")),
    (("Euphrates", "Al Furat", "Firat"), ("Euphrate", "Euphrates", "Euphrat", "Éufrates", "Eufrate", "Eufrates")),
    (("Tigris", "Dicle"), ("Tigre", "Tigris", "Tigri")),
    (("St. Lawrence",), ("Saint-Laurent", "Saint Lawrence", "Sankt-Lorenz-Strom", "San Lorenzo", "São Lourenço")),
    (("Zambezi",), ("Zambèze", "Zambezi", "Sambesi", "Zambeze")),
    (("Sénégal",), ("Sénégal", "Senegal")),
    (("Severnaya Dvina",), ("Dvina septentrionale", "Northern Dvina", "Nördliche Dwina", "Dvina Septentrional")),
    (("Amu  Darya",), ("Amou-Daria", "Amu Darya", "Amudarja", "Amu Daria")),
    (("Syr  Darya",), ("Syr-Daria", "Syr Darya", "Syrdarja", "Sir Daria")),
    (("São  Francisco",), ("São Francisco", "San Francisco")),
    (("Ayeyarwady",), ("Irrawaddy", "Ayeyarwady", "Irawadi")),
    (("Salween", "Nu"), ("Salouen", "Salween", "Saluen")),
    (("Heilong Jiang", "Amur"), ("Amour", "Amur")),
    (("Orinoco",), ("Orénoque", "Orinoco", "Orinoko")),
    (("Ural",), ("Oural", "Ural")),
    (("Yenisey",), ("Ienisseï", "Yenisei", "Yenisey", "Jenissei", "Yeniséi", "Enisej")),
    (("Lena",), ("Léna", "Lena")),
    (("Neva",), ("Néva", "Neva", "Newa")),
    (("Paraná",), ("Parana", "Paraná")),
    (("Ebro",), ("Èbre", "Ebro", "Ebre")),
    (("Po",), ("Pô", "Po")),
    (("Tevere",), ("Tibre", "Tiber", "Tíber", "Tevere", "Tibre")),
    (("Mississippi",), ("Mississippi", "Misisipi")),
    (("Missouri",), ("Missouri", "Misuri")),
    (("Volga",), ("Volga", "Wolga")),
    (("Seine",), ("Seine", "Sena")),
    (("Loire",), ("Loire", "Loira")),
    (("Rhône",), ("Rhône", "Rhone", "Ródano", "Rodano", "Ródano")),
    (("Garonne",), ("Garonne", "Garona")),
    (("Meuse", "Maas"), ("Meuse", "Maas", "Mosa")),
    (("Moselle", "Mosel"), ("Moselle", "Mosel", "Mosela", "Mosella")),
]
COARSE_TOLERANCE = 0.4  # degrees: a wide frame's outlines simplified by this (a world map's pixel is about 1°)
COARSE_SPECK = 0.25  # square degrees: smaller islands left out of a wide frame's outline (not a country's largest)
DETAIL = 400  # a place's extent over this: the least its drawing keeps (a map draws it about 230 points wide)
TILE = 4  # degrees: a large area's name has a place in each tile this wide
RIVER_GAP = 1  # degrees: a river's parts this near each other one river (two Colorados apart)
# Reliefs Natural Earth misnames (its French name of the Apennines is the Ligurian ones'):
# their names added, as RIVER_NAMES'
# RIVER_NAMES' rivers in each of the page's languages (fr, en, de, es, it, pt; "" none known),
# by Natural Earth's first name of them: the name a map writes in its page's language
# A river Natural Earth names after the one it flows into, its course drawn on with it as the
# longest stem (the Paraguay as the Paraná's, from Corrientes up to the Mato Grosso): (Natural
# Earth's name, the point where it joins, a point on it upstream, its own name). Its course
# from there cut and named its own (river_parts)
RIVER_PARTS = [
    ("Paraná", (-58.605, -27.315), (-57.6, -21.0), "Paraguay"),
]


def regional_rivers(europe: dict, north_america: dict, australia: dict, world: dict) -> dict:
    """Natural Earth's regional rivers the world's layer lacks: Europe's all (as ever), North
    America's and Australia's each the world's has not, of its name within REGIONAL_SAME of it
    (its line kept, never drawn twice; another river of the name elsewhere, South Carolina's
    Cooper, Australia's kept), North America's only from REGIONAL_LEAST km long."""
    known: dict = defaultdict(list)
    for f in world["features"]:
        if f["geometry"]:
            known[(f["properties"].get("name") or "").strip()].append(shape(f["geometry"]))
    out = list(europe["features"])
    for layer, least in ((north_america, REGIONAL_LEAST), (australia, 0)):
        length: dict = defaultdict(float)
        kept = []
        for f in layer["features"]:
            name = (f["properties"].get("name") or "").strip()
            if not name or not f["geometry"] or f["properties"].get("featurecla") not in REGIONAL_KINDS:
                continue
            g = shape(f["geometry"])
            if any(g.distance(w) <= REGIONAL_SAME for w in known.get(name, ())):
                continue
            length[name] += g.length * 111.32 * math.cos(math.radians(g.centroid.y))
            kept.append(f)
        for f in kept:
            p = f["properties"]
            if length[(p.get("name") or "").strip()] >= least:
                # (its names in the languages without their word for river: "Georgina River",
                # "Río Georgina": Georgina, as Wikidata's, short_river)
                own = (p.get("name") or "").strip()
                p = {
                    k: short_river(v, own) if k.startswith("name_") and isinstance(v, str) and v else v
                    for k, v in p.items()
                }
                # (a river that runs only in the rains, Australia's Cooper Creek: drawn dashed)
                if p.get("featurecla") == "River (Intermittent)":
                    p = {**p, "featurecla": "River", "_intermittent": True}
                out.append({**f, "properties": p})
    return {"features": out}


def river_parts(features: list) -> list:
    """Natural Earth's river features, a river named after the one it flows into (RIVER_PARTS)
    cut where it joins, its course upstream named its own (its languages' names: river_labels')."""
    out = []
    for feature in features:
        p = feature["properties"]
        rules = [r for r in RIVER_PARTS if (p.get("name") or "").strip() == r[0]]
        if not rules or not feature["geometry"] or p.get("featurecla") != "River":
            out.append(feature)
            continue
        lines = list(parts(shape(feature["geometry"])))
        for _, join, on, own in rules:
            cut = []
            for line in lines:
                coords = list(line.coords)
                # (cut at its point nearest the join, when the join is on it)
                i = min(range(len(coords)), key=lambda j: math.dist(coords[j], join))
                if math.dist(coords[i], join) <= 0.05 and 0 < i < len(coords) - 1:
                    cut += [shapely.LineString(coords[: i + 1]), shapely.LineString(coords[i:])]
                else:
                    cut.append(line)
            lines = cut
            # (its course: the pieces upstream of the join, the one through `on` and those
            # joined to it, none past the join)
            tributary = [min(lines, key=lambda g: g.distance(shapely.Point(on)))]
            # (a feature of that name elsewhere, the upper Paraná from the same join: none of it)
            if tributary[0].distance(shapely.Point(on)) > 0.5:
                continue
            grown = True
            while grown:
                grown = False
                for g in lines:
                    if g not in tributary and any(
                        g.distance(t) < 1e-6 and shapely.Point(join).distance(g.intersection(t)) > 1e-3
                        for t in tributary
                    ):
                        tributary.append(g)
                        grown = True
            rest = [g for g in lines if g not in tributary]
            out.append(
                {
                    **feature,
                    "properties": {"name": own, "name_en": own, "featurecla": "River"},
                    "geometry": shapely.geometry.mapping(shapely.MultiLineString(tributary)),
                }
            )
            lines = rest
        if lines:
            out.append({**feature, "geometry": shapely.geometry.mapping(shapely.MultiLineString(lines))})
    return out


RIVER_LANGUAGES = {
    "Rhine": ("Rhin", "Rhine", "Rhein", "Rin", "Reno", "Reno"),
    "Danube": ("Danube", "Danube", "Donau", "Danubio", "Danubio", "Danúbio"),
    "Thames": ("Tamise", "Thames", "Themse", "Támesis", "Tamigi", "Tâmisa"),
    "Nile": ("Nil", "Nile", "Nil", "Nilo", "Nilo", "Nilo"),
    "Abay": ("Nil Bleu", "Blue Nile", "Blauer Nil", "Nilo Azul", "Nilo Azzurro", "Nilo Azul"),
    "Amazonas": ("Amazone", "Amazon", "Amazonas", "Amazonas", "Rio delle Amazzoni", "Rio Amazonas"),
    "Yangtze": ("Yangzi Jiang", "Yangtze", "Jangtsekiang", "", "Fiume Azzurro", ""),
    "Huang": ("Fleuve Jaune", "Yellow River", "Gelber Fluss", "Río Amarillo", "Fiume Giallo", "Rio Amarelo"),
    "Ganges": ("Gange", "Ganges", "Ganges", "Ganges", "Gange", "Ganges"),
    "Mekong": ("Mékong", "Mekong", "Mekong", "Mekong", "Mekong", "Mecong"),
    "Dnepre": ("Dniepr", "Dnieper", "Dnepr", "Dniéper", "Dnepr", ""),
    "Vistula": ("Vistule", "Vistula", "Weichsel", "Vístula", "Vistola", "Vístula"),
    "Oder": ("Oder", "Oder", "Oder", "", "Oder", ""),
    "Elbe": ("Elbe", "Elbe", "Elbe", "Elba", "Elba", "Elba"),
    "Tajo": ("Tage", "Tagus", "Tajo", "Tajo", "Tago", "Tejo"),
    "Euphrates": ("Euphrate", "Euphrates", "Euphrat", "Éufrates", "Eufrate", "Eufrates"),
    "Tigris": ("Tigre", "Tigris", "Tigris", "Tigris", "Tigri", "Tigre"),
    "St. Lawrence": (
        "Saint-Laurent",
        "Saint Lawrence",
        "Sankt-Lorenz-Strom",
        "San Lorenzo",
        "San Lorenzo",
        "São Lourenço",
    ),
    "Zambezi": ("Zambèze", "Zambezi", "Sambesi", "Zambeze", "", "Zambeze"),
    "Sénégal": ("Sénégal", "Senegal", "Senegal", "Senegal", "Senegal", "Senegal"),
    "Severnaya Dvina": ("Dvina septentrionale", "Northern Dvina", "Nördliche Dwina", "Dvina Septentrional", "", ""),
    "Amu  Darya": ("Amou-Daria", "Amu Darya", "Amudarja", "Amu Daria", "Amu Darya", ""),
    "Syr  Darya": ("Syr-Daria", "Syr Darya", "Syrdarja", "Sir Daria", "Syr Darya", ""),
    "São  Francisco": (
        "São Francisco",
        "São Francisco",
        "São Francisco",
        "San Francisco",
        "São Francisco",
        "São Francisco",
    ),
    "Ayeyarwady": ("Irrawaddy", "Irrawaddy", "Irawadi", "Irawadi", "Irrawaddy", ""),
    "Salween": ("Salouen", "Salween", "Saluen", "Salween", "Salween", "Salween"),
    "Heilong Jiang": ("Amour", "Amur", "Amur", "Amur", "Amur", "Amur"),
    "Orinoco": ("Orénoque", "Orinoco", "Orinoko", "Orinoco", "Orinoco", "Orinoco"),
    "Ural": ("Oural", "Ural", "Ural", "Ural", "Ural", "Ural"),
    "Yenisey": ("Ienisseï", "Yenisei", "Jenissei", "Yeniséi", "Enisej", ""),
    "Lena": ("Léna", "Lena", "Lena", "Lena", "Lena", "Lena"),
    "Neva": ("Néva", "Neva", "Newa", "Neva", "Neva", "Neva"),
    "Paraná": ("Parana", "Paraná", "Paraná", "Paraná", "Paraná", "Paraná"),
    "Ebro": ("Èbre", "Ebro", "Ebro", "Ebro", "Ebro", "Ebro"),
    "Po": ("Pô", "Po", "Po", "Po", "Po", ""),
    "Tevere": ("Tibre", "Tiber", "Tiber", "Tíber", "Tevere", "Tibre"),
    "Mississippi": ("Mississippi", "Mississippi", "Mississippi", "Misisipi", "Mississippi", "Mississippi"),
    "Missouri": ("Missouri", "Missouri", "Missouri", "Misuri", "Missouri", "Missouri"),
    "Volga": ("Volga", "Volga", "Wolga", "Volga", "Volga", "Volga"),
    "Seine": ("Seine", "Seine", "Seine", "Sena", "", "Sena"),
    "Loire": ("Loire", "Loire", "Loire", "Loira", "Loira", ""),
    "Rhône": ("Rhône", "Rhone", "Rhone", "Ródano", "Rodano", "Ródano"),
    "Garonne": ("Garonne", "Garonne", "Garonne", "Garona", "", "Garona"),
    "Meuse": ("Meuse", "Meuse", "Maas", "Mosa", "Mosa", "Mosa"),
    "Moselle": ("Moselle", "Moselle", "Mosel", "Mosela", "Mosella", "Mosela"),
}


RELIEF_NAMES = [
    (("APPENNINI",), ("Apennins", "Apennines", "Apennin", "Apeninos", "Appennini", "Apeninos")),
]
# What a relief is drawn as: Natural Earth's classes
RELIEF_KINDS = {
    "Range/mtn": "mountain", "Foothills": "mountain", "Gorge": "mountain",
    "Plateau": "plateau", "Desert": "desert",
    "Plain": "plain", "Lowland": "plain", "Basin": "plain", "Valley": "plain", "Delta": "plain",
    "Wetlands": "plain", "Tundra": "plain",
    "Pen/cape": "land", "Peninsula": "land", "Isthmus": "land", "Island": "land",
    "Island group": "land", "Coast": "land", "Geoarea": "land", "Continent": "land",
}  # fmt: skip


def ints(points) -> list:
    return [[round(x * SCALE), round(y * SCALE)] for x, y in points]


def on_grid(polygon) -> list:
    """A polygon's outer rings on the atlas's grid (its hundredth of a degree), kept valid: each
    point rounded alone made a small land's sides cross (Bermuda, Kiribati, Norway's fjords at
    1:10m), a name's or a corner's test on its land then wrong there."""
    snapped = shapely.set_precision(shapely.make_valid(polygon), 1 / SCALE)
    return [list(g.exterior.coords)[:-1] for g in parts(snapped) if g.geom_type == "Polygon" and g.area > 0]


def parts(geometry) -> list:
    """A shapely geometry's single parts (its polygons, its lines), at any depth: a collection's
    multipolygon's too (make_valid's, of a small outline its points' rounding made cross itself)."""
    if geometry.is_empty:
        return []
    if not hasattr(geometry, "geoms"):
        return [geometry]
    return [part for g in geometry.geoms for part in parts(g)]


def polygonal(geometry):
    """A geometry's polygons, as one multipolygon: the lines and points a difference or an
    intersection leaves (where two shapes only touch) left out."""
    return shapely.MultiPolygon([g for g in parts(geometry) if g.geom_type == "Polygon"])


def ring_shapes(rings: list) -> list:
    """Rings on the atlas's grid (hundredths of a degree) as shapes in degrees, each made valid
    (a ring of fewer than three points none)."""
    return [shapely.make_valid(shapely.Polygon([(x / SCALE, y / SCALE) for x, y in r])) for r in rings if len(r) >= 3]


def land_of(rings: list):
    """Rings on the atlas's grid as one land in degrees (`ring_shapes`, joined)."""
    return shapely.union_all(ring_shapes(rings))


def simplified_together(shapes: list, tolerance: float, grid: float = 1 / SCALE) -> list:
    """Shapes that tile the land (countries, a country's regions, a year's states) simplified
    together, a border two share one line (shapely's coverage simplification: each simplified
    alone, two neighbours drew theirs apart), then put on the atlas's grid together (`grid`, a
    hundredth of a degree), kept valid: rounding each point alone made rings cross themselves
    (Norway's fjords), and two neighbours' common points stay common. Each shape's polygons
    only (`polygonal`)."""
    simple = shapely.coverage_simplify([polygonal(g) for g in shapes], tolerance)
    return list(shapely.set_precision(simple, grid))


def tolerance(*geometries) -> float:
    """How much a drawing of these keeps: what its map can show, TOLERANCE at least (Russia's
    regions drawn coarser than France's: they are never seen at France's scale)."""
    x0, y0, x1, y1 = shapely.total_bounds(geometries)
    return max(TOLERANCE, min(max(x1 - x0, y1 - y0), 180) / DETAIL)


# A point this near the 180th meridian is on it: Natural Earth cuts its shapes at 179.999897°,
# some a little short of it (the Aleutians' halves at 179.992° and -179.987°)
MERIDIAN_GAP = TOLERANCE


def joined_across(geometry):
    """A shape Natural Earth cuts along the 180th meridian (the Bering Sea, the Aleutians), its
    halves at either edge of the world, as one shape on its larger half's side: the smaller half
    moved by 360°, the two joined along the meridian. Its halves apart, as wide as the world,
    were simplified as coarsely as an ocean (the Bering Sea's west a wedge of nine points), each
    its own way along the meridian, a seam between them. A shape off the meridian, or round the
    whole world (the Arctic Ocean), as it is."""
    polygons = [g for g in parts(geometry) if g.geom_type == "Polygon"]
    if not polygons or shapely.total_bounds(polygons)[2] - shapely.total_bounds(polygons)[0] <= 300:
        return geometry
    east = sum(g.area for g in polygons if g.centroid.x > 0)
    west = sum(g.area for g in polygons if g.centroid.x <= 0)
    shift = -360 if east < west else 360

    def onto_meridian(xy):  # (both halves' edges exactly on it: joined, no sliver between them)
        near = np.abs(np.abs(xy[:, 0]) - 180) < MERIDIAN_GAP
        xy[near, 0] = np.sign(xy[near, 0]) * 180
        return xy

    moved = []
    for g in polygons:
        g = shapely.make_valid(shapely.transform(g, onto_meridian))
        moved.append(shapely.affinity.translate(g, shift) if (g.centroid.x > 0) == (shift < 0) else g)
    x0, _, x1, _ = shapely.total_bounds(moved)
    if x1 - x0 > 300:  # (round the whole world: no side to join it on)
        return geometry
    return shapely.union_all(moved)


def area_of(geometry, simplify: float | None = None) -> dict:
    """A drawn area: its outer rings (simplified, unless it already is: `simplify` its
    tolerance; its parts too small to see left out but its largest), the places a name goes
    (each part's point farthest inside it, the largest first). A shape across the 180th
    meridian joined on one side of it first (`joined_across`)."""
    geometry = joined_across(geometry)
    detail = simplify or tolerance(geometry)
    polygons = sorted(parts(geometry.simplify(detail) if simplify is None else geometry), key=lambda g: -g.area)
    polygons = [g for g in polygons if g.geom_type == "Polygon"]
    if not polygons:
        return {}
    kept = [g for g in polygons if g.area >= (3 * detail) ** 2] or polygons[:1]
    rings = one_side([ring for g in kept for ring in on_grid(g)])
    rings = [ints(r) for r in rings if len(r) >= 3]
    if not rings:  # (smaller than the grid: nothing to draw)
        return {}
    # Where its name goes: each part's point farthest inside; a large one's, in each tile too
    # (an ocean named wherever a map shows it)
    pieces = list(kept[:8])
    x0, y0, x1, y1 = geometry.bounds
    tile = TILE
    if max(x1 - x0, y1 - y0) > 2 * TILE:
        for i in range(math.ceil((x1 - x0) / tile)):
            for j in range(math.ceil((y1 - y0) / tile)):
                square = shapely.box(x0 + i * tile, y0 + j * tile, x0 + (i + 1) * tile, y0 + (j + 1) * tile)
                piece = max(parts(kept[0].intersection(square)), key=lambda g: g.area, default=None)
                if piece is not None and piece.geom_type == "Polygon" and piece.area >= tile * tile / 8:
                    pieces.append(piece)
    frame = box(rings)
    places = []
    for g in pieces:
        point = polylabel(g, tolerance=0.05)
        places.append([round(on_side(point.x, frame) * SCALE), round(point.y * SCALE)])
    return {"b": frame, "r": rings, "at": places}


def named(all_names: list[str], extra: dict) -> dict:
    return {"n": all_names, "k": sorted({fold(n) for n in all_names})} | extra


def km2(geometry) -> float:
    """A shape's area in square kilometres (its degrees at its latitude)."""
    return geometry.area * 111.32**2 * math.cos(math.radians(geometry.centroid.y))


def drawn_lakes(lakes: dict, lakes_10m: dict, reservoirs: dict | None = None) -> dict:
    """The lakes every map draws (atlas.cbor's, waters.cbor's): the 1:50m ones, then the 1:10m
    ones of LAKE_LEAST km² or more that are none of them (the reservoirs of the Volga, the
    Dnieper, the Tagus): a river's line stops at a lake drawn, never at one left out. A
    reservoir, its year ("_year": reservoir_year's): a past map before it draws its river."""
    known = [shapely.make_valid(shape(f["geometry"])) for f in lakes["features"] if f["geometry"]]
    tree = shapely.STRtree(known)
    out = list(lakes["features"])
    for feature in lakes_10m["features"]:
        if not feature["geometry"]:
            continue
        lake = shapely.make_valid(shape(feature["geometry"]))
        if km2(lake) < LAKE_LEAST:
            continue
        within = sum(lake.intersection(known[i]).area for i in tree.query(lake))
        if within < LAKE_SAME * lake.area:
            out.append(feature)
    ten = [f for f in lakes_10m["features"] if f["geometry"]]
    shapes = [shapely.make_valid(shape(f["geometry"])) for f in ten]
    ten_tree = shapely.STRtree(shapes)
    dated = []
    for feature in out:
        year = reservoir_year(feature, ten, shapes, ten_tree, reservoirs or {}) if feature["geometry"] else None
        dated.append(feature if year is None else {**feature, "properties": {**feature["properties"], "_year": year}})
    return {"features": dated}


def reservoir_year(feature: dict, ten: list, shapes: list, tree, reservoirs: dict) -> int | None:
    """The year a reservoir was filled: Natural Earth's (its 1:10m lake's for a 1:50m one, by
    its Wikidata item or its area), else Wikidata's (inception, service entry); none for a lake,
    a reservoir of no year, or one Wikidata calls a natural lake only (a lake a dam raised)."""
    p = feature["properties"]
    if p.get("featurecla") != "Reservoir":
        return None
    item = p.get("wikidataid")
    facts = reservoirs.get(item or "", {})
    kinds = set(facts.get("t", ()))
    if kinds & NATURAL_LAKES and not kinds & MADE_LAKES:
        return None
    year = p.get("year") or 0
    if year <= 0:
        lake = shapely.make_valid(shape(feature["geometry"]))
        same = [ten[i] for i in tree.query(lake) if item and ten[i]["properties"].get("wikidataid") == item]
        same += [ten[i] for i in tree.query(lake) if lake.intersection(shapes[i]).area > LAKE_SAME * lake.area]
        year = next((y for f in same if (y := f["properties"].get("year") or 0) > 0), 0)
    if year <= 0:
        year = facts.get("y") or 0
    return year if year > 0 else None


def reservoir_items(*lakes: dict) -> list[str]:
    """The Wikidata items of Natural Earth's reservoirs (1:50m and 1:10m)."""
    return sorted(
        {
            f["properties"]["wikidataid"]
            for found in lakes
            for f in found["features"]
            if f["properties"].get("featurecla") == "Reservoir" and f["properties"].get("wikidataid")
        }
    )


def reservoir_facts(items: list[str], refresh: bool = False) -> dict[str, dict]:
    """Each reservoir's kinds (its P31 items) and year (inception, else service entry) from
    Wikidata (CC0), by its item, as RESERVOIRS_FILE keeps them; the items it lacks asked (all
    with `refresh`), then kept."""
    kept = {} if refresh or not RESERVOIRS_FILE.is_file() else json.loads(RESERVOIRS_FILE.read_text(encoding="utf-8"))
    asked = [i for i in items if i not in kept]
    for start in range(0, len(asked), 200):
        batch = asked[start : start + 200]
        query = (
            "SELECT ?i ?t ?d WHERE { VALUES ?i {"
            + " ".join(f"wd:{i}" for i in batch)
            + "} OPTIONAL { ?i wdt:P31 ?t } OPTIONAL { ?i wdt:P571|wdt:P729 ?d } }"
        )
        url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
        found: dict = {i: {"t": set(), "y": None} for i in batch}
        for b in download(f"wikidata-reservoirs-{start}.json", None, url)["results"]["bindings"]:
            item = found[b["i"]["value"].rsplit("/", 1)[1]]
            if "t" in b:
                item["t"].add(b["t"]["value"].rsplit("/", 1)[1])
            year = re.match(r"-?\d+", b.get("d", {}).get("value", ""))
            if year and int(year.group()) > 0:
                item["y"] = min(item["y"] or 9999, int(year.group()))
        kept |= {i: {"t": sorted(f["t"]), "y": f["y"]} for i, f in found.items()}
    kept = {i: kept[i] for i in items}
    text = json.dumps(kept, separators=(",", ":"))[1:-1].replace('},"', '},\n"').join("{}")
    written(RESERVOIRS_FILE, (text + "\n").encode())
    return kept


def rivers(main_rivers: dict, europe: dict, lakes: dict | None = None) -> list:
    """The rivers, by name: Natural Earth's River lines, and its Lake Centerlines (a river
    through a lake) where no lake is drawn (`lakes`, drawn_lakes'): a reservoir the map draws
    the line stops at, one it doesn't the line crosses: never a hole in the river. Its course
    through a reservoir of a year (drawn_lakes' "_year"), kept ("h": that year, its lines): a
    past map before it draws the river there, not the reservoir."""
    aliases = {fold(part): i for i, (found, _) in enumerate(RIVER_NAMES) for part in found}
    # (each lake as it is drawn, simplified: the line stops at the shore the map draws, never
    # short of it in a narrow arm the drawing leaves out)
    drawn = [lake_rings({"features": [f]}) for f in (lakes or {"features": []})["features"] if f["geometry"]]
    water = land_of([ring for rings in drawn for lake in rings for ring in lake.get("r", [])])
    shapely.prepare(water)
    # (the reservoirs of a year, each as drawn)
    dated = [
        (
            lake["y"],
            land_of(lake["r"]),
        )
        for rings in drawn
        for lake in rings
        if lake.get("y") and lake.get("r")
    ]
    groups: dict = defaultdict(list)
    for feature in river_parts(main_rivers["features"]) + europe["features"]:
        p = feature["properties"]
        own = (p.get("name") or "").strip()
        kind = p.get("featurecla")
        if not own or kind not in ("River", "Lake Centerline") or not feature["geometry"]:
            continue
        line = shape(feature["geometry"])
        hidden: list = []
        if kind == "Lake Centerline":
            hidden = [(year, line.intersection(lake)) for year, lake in dated if lake.intersects(line)]
            hidden = [(year, g) for year, g in hidden if not g.is_empty and g.length > 0]
            line = line.difference(water) if water.intersects(line) else line
            if line.is_empty and not hidden:
                continue
        key = aliases.get(fold(own), fold(own))
        groups[key].append(
            (names(p, own, p.get("name_en") or ""), line, in_languages(p), hidden, bool(p.get("_intermittent")))
        )
    out = []
    for key, found in groups.items():
        # Its parts near each other: one river each (the Colorado of the United States, Argentina's)
        clusters: list[list] = []

        def course(item) -> object:  # (where it runs: its course through reservoirs too)
            return shapely.union_all([item[1], *(g for _, g in item[3])])

        for item in found:
            near = [c for c in clusters if any(course(item).distance(course(other)) <= RIVER_GAP for other in c)]
            for c in near:
                clusters.remove(c)
            clusters.append([item] + [x for c in near for x in c])
        for cluster in clusters:
            whole = shapely.line_merge(shapely.union_all([g for _, g, _, _, _ in cluster if not g.is_empty]))
            line = whole.simplify(tolerance(whole) / 2)
            lines = one_side([list(g.coords) for g in parts(line) if len(g.coords) >= 2])
            lines = [ints(points) for points in lines]
            if not lines:
                continue
            by_year: dict = defaultdict(list)
            for _, _, _, hidden, _ in cluster:
                for year, g in hidden:
                    by_year[year].append(g)
            under = []
            for year, found_lines in sorted(by_year.items()):
                merged = shapely.line_merge(shapely.union_all(found_lines)).simplify(tolerance(whole) / 2)
                kept = [
                    ints(points) for points in one_side([list(g.coords) for g in parts(merged) if len(g.coords) >= 2])
                ]
                if kept:
                    under.append({"y": year, "l": kept})
            own = [n for found_names, _, _, _, _ in cluster for n in found_names]
            all_names = list(dict.fromkeys(list(RIVER_NAMES[key][1]) + own if isinstance(key, int) else own))
            river = named(
                all_names,
                {"b": box(lines), "l": lines, "len": round(line.length * 10)}
                | ({"h": under} if under else {})
                # (dry but in the rains, all its lines: drawn dashed)
                | ({"i": 1} if all(item[4] for item in cluster) else {}),
            )
            curated = RIVER_LANGUAGES.get(RIVER_NAMES[key][0][0], ()) if isinstance(key, int) else ()
            out.append(
                tagged(
                    river, dict(zip(CLDR_LANGUAGES, curated, strict=False)), *(langs for _, _, langs, _, _ in cluster)
                )
            )
    return out


RIVERS_FILE = ROOT / "tools" / "atlas-rivers.json"  # what Wikidata gave for the rivers, kept
# Wikidata's watercourses (a river, a stream, a canal…: watercourse and its subclasses)
WATERCOURSE = "Q355304"
RIVER_NEAR = 1  # degrees: a Wikidata watercourse's point this near a river's box is that river's
RIVER_PIECES = 3  # degrees: a river's piece this near another of its name found is the same river
# A river's name as Wikidata labels it with a word for river ("fleuve Columbia", "Rio Ob", "Río
# Irtich", "Columbia River" copied into German): the word left off on the map, unless the
# river's English name has it ("Rio Grande"), its whole label a key still
RIVER_WORDS = ("fleuve", "rivière", "riviere", "río", "rio", "fiume", "fluss", "river")


def river_key(river: dict) -> str:
    """A river's key in RIVERS_FILE: its English name and its box's middle, in degrees."""
    english = river["n"][river["ln"][1]] if river.get("ln") and river["ln"][1] >= 0 else river["n"][0]
    x0, y0, x1, y1 = river["b"]
    return f"{english} {round((x0 + x1) / 2 / SCALE)} {round((y0 + y1) / 2 / SCALE)}"


def river_variants(name: str) -> list[str]:
    """The labels a river is looked for by: its name as Natural Earth writes it, without its
    accents and apostrophes ("Purús": "Purus", "Tom’": "Tom"), each with " River" too."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    plain = re.sub(r"[’'ʼ`]", "", plain)
    return sorted({v for base in (name, plain) for v in (base, f"{base} River")})


def chosen_river(items: list[str], points: dict, links: dict, line) -> str | None:
    """Among Wikidata's watercourses of a river's name near it, the river: the only one; else
    the one far better known (its Wikipedias: the Congo, not an Angolan stream of its name);
    else the nearest to its line by far; else none."""
    if len(items) == 1:
        return items[0]
    known = sorted(items, key=lambda i: -links.get(i, 0))
    if links.get(known[0], 0) >= max(3, 3 * links.get(known[1], 0)):
        return known[0]
    far = sorted((min(line.distance(shapely.Point(p)) for p in points[i]), i) for i in items)
    return far[0][1] if far[0][0] < 0.5 and far[1][0] > 2 * far[0][0] else None


def short_river(label: str, english: str) -> str:
    """A river's label without its word for river ("fleuve Columbia": "Columbia"), unless its
    English name has that word ("Rio Grande"), nor what Wikidata tells it apart by ("Lurio
    (Fluss)": "Lurio")."""
    label = re.sub(r"\s*\([^)]*\)$", "", label).strip()
    words = set(fold(english).split())
    for word in RIVER_WORDS:
        if word in words:
            continue
        folded = fold(label)
        if folded.startswith(word + " ") and len(label) > len(word) + 1:
            label = label[len(word) + 1 :].strip()
        elif folded.endswith(" " + word):
            label = label[: -len(word) - 1].strip()
    return label[:1].upper() + label[1:] if label else label


def river_labels(rivers_found: list, refresh: bool = False) -> dict[str, dict]:
    """Each river's Wikidata item and labels in the page's languages (CC0), by river_key, as
    RIVERS_FILE keeps them; the rivers it lacks asked (all with `refresh`), then kept. A river
    is the watercourse its name (river_variants') labels or aliases in one of the page's
    languages whose point (P625) lies within RIVER_NEAR of its box (chosen_river's choice
    among several), else its nearby piece's of its name; none found: kept as none, never
    asked again."""
    kept = {} if refresh or not RIVERS_FILE.is_file() else json.loads(RIVERS_FILE.read_text(encoding="utf-8"))
    keys = {river_key(r): r for r in rivers_found}
    missing = [k for k in keys if k not in kept]

    def sparql(query: str) -> list:
        request = urllib.request.Request(
            WIKIDATA_SPARQL,
            data=urllib.parse.urlencode({"query": query, "format": "json"}).encode(),
            headers={"User-Agent": "notosaurus-atlas (tools/atlas.py)"},
        )
        return json.loads(asked_bytes(request))["results"]["bindings"]

    def asked_bytes(request) -> bytes:
        return asked(request, timeout=300, waits=(10, 30, 60))

    english = {k: k.rsplit(" ", 2)[0] for k in missing}
    variants: dict = defaultdict(set)
    for name in english.values():
        for v in river_variants(name):
            variants[v].add(name)
    labels_asked = sorted(variants)
    items: dict = defaultdict(set)
    points: dict = defaultdict(set)
    links: dict = {}  # (its articles in Wikipedias: how known it is)
    for start in range(0, len(labels_asked), 40):
        batch = labels_asked[start : start + 40]
        query = (
            "SELECT ?i ?s ?c ?n WHERE { VALUES ?s {"
            # (its name as Natural Earth gives it is often its country's: "Caquetá", "Guainía")
            + " ".join(json.dumps(n) + "@" + lang for n in batch for lang in CLDR_LANGUAGES)
            + "} { ?i rdfs:label ?s } UNION { ?i skos:altLabel ?s } "
            + f"?i wdt:P31/wdt:P279* wd:{WATERCOURSE}. OPTIONAL {{ ?i wdt:P625 ?c }} "
            + "OPTIONAL { ?i wikibase:sitelinks ?n } }"
        )
        for b in sparql(query):
            item = b["i"]["value"].rsplit("/", 1)[1]
            for name in variants[b["s"]["value"]]:
                items[name].add(item)
            links[item] = int(b.get("n", {}).get("value", 0))
            found = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", b.get("c", {}).get("value", ""))
            if found:
                points[item].add((float(found[1]), float(found[2])))
    chosen = {}
    for k in missing:
        river = keys[k]
        x0, y0, x1, y1 = (v / SCALE for v in river["b"])
        near = [
            i
            for i in items.get(english[k], ())
            if any(
                x0 - RIVER_NEAR <= x <= x1 + RIVER_NEAR and y0 - RIVER_NEAR <= y <= y1 + RIVER_NEAR
                for x, y in points[i]
            )
        ]
        line = shapely.MultiLineString(
            [[(x / SCALE, y / SCALE) for x, y in part] for part in river["l"] if len(part) >= 2]
        )
        near = [chosen_river(near, {i: points[i] for i in near}, links, line)] if near else []
        near = [i for i in near if i]
        chosen[k] = near[0] if len(near) == 1 else None
    # A piece of a river Natural Earth cut (the Brahmaputra's Tibetan course): its piece's
    # item nearby of its name, when it found none of its own
    found_items = {k: v["q"] for k, v in kept.items() if v.get("q")} | {k: i for k, i in chosen.items() if i}

    def apart(a: str, b: str) -> float:
        (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = ([v / SCALE for v in keys[k]["b"]] for k in (a, b))
        return max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1, 0)

    for k in [k for k, i in chosen.items() if not i]:
        same = [
            o
            for o in found_items
            if o != k and o in keys and o.rsplit(" ", 2)[0] == english[k] and apart(k, o) <= RIVER_PIECES
        ]
        if len({found_items[o] for o in same}) == 1:
            chosen[k] = found_items[same[0]]
    wanted = sorted({i for i in chosen.values() if i})
    found_labels: dict = defaultdict(dict)
    for start in range(0, len(wanted), 300):
        query = (
            "SELECT ?i ?l WHERE { VALUES ?i {"
            + " ".join(f"wd:{i}" for i in wanted[start : start + 300])
            + '} ?i rdfs:label ?l. FILTER(LANG(?l) IN ("fr","en","de","es","it","pt")) }'
        )
        for b in sparql(query):
            found_labels[b["i"]["value"].rsplit("/", 1)[1]][b["l"]["xml:lang"]] = b["l"]["value"]
    for k, item in chosen.items():
        kept[k] = (
            {
                "q": item,
                **{lang: found_labels[item][lang] for lang in CLDR_LANGUAGES if lang in found_labels.get(item, {})},
            }
            if item
            else {"q": None}
        )
    kept = {k: kept[k] for k in sorted(keys)}
    text = json.dumps(kept, ensure_ascii=False, separators=(",", ":"))[1:-1].replace('},"', '},\n"').join("{}")
    written(RIVERS_FILE, (text + "\n").encode())
    return kept


def _named_rivers(rivers_found: list, labels: dict) -> list:
    """The rivers with their names in the page's languages they lack, Wikidata's (river_labels'),
    its word for river left off ("Irtych", "Douro", "Dniestr"); its whole labels keys too."""
    out = []
    for river in rivers_found:
        entry = labels.get(river_key(river), {})
        if not entry.get("q"):
            out.append(river)
            continue
        river = {**river, "n": list(river["n"]), "k": list(river["k"])}
        english = river["n"][river["ln"][1]] if river.get("ln") and river["ln"][1] >= 0 else river["n"][0]
        own = {lang: river["n"][j] for lang, j in zip(CLDR_LANGUAGES, river.get("ln", ()), strict=False) if j >= 0}
        theirs = {lang: short_river(entry[lang], english) for lang in CLDR_LANGUAGES if entry.get(lang)}
        river = tagged(river, own, theirs)
        river["k"] = sorted(set(river["k"]) | {fold(entry[lang]) for lang in CLDR_LANGUAGES if entry.get(lang)})
        out.append(river)
    return out


def reliefs(regions: dict) -> list:
    added = {fold(part): more for found, more in RELIEF_NAMES for part in found}
    out = []
    for feature in regions["features"]:
        p = feature["properties"]
        kind = RELIEF_KINDS.get(p.get("FEATURECLA"))
        drawn = area_of(shape(feature["geometry"])) if kind and feature["geometry"] else {}
        if drawn:
            more = added.get(fold(p["NAME"]), ())
            all_names = list(dict.fromkeys([*more, *names(p, p["NAME"], p.get("NAMEALT") or "")]))
            curated = dict(zip(CLDR_LANGUAGES, more, strict=False)) if len(more) >= len(CLDR_LANGUAGES) else {}
            out.append(tagged(named(all_names, drawn | {"c": kind}), curated, in_languages(p)))
    return out


# Seas' and oceans' short names that their long ones don't give (water_keys does the rest:
# "Méditerranée", "Atlantic"), by Natural Earth's English name
WATER_NAMES = {
    "Atlantic Ocean": ("Atlantik",),
    "Pacific Ocean": ("Pazifik",),
    "Indian Ocean": ("Indik",),
    "Adriatic Sea": ("Adria",),
    "Aegean Sea": ("Ägäis",),
    "Caribbean Sea": ("Caraïbes", "Karibik", "Caribe", "mar do Caribe", "Caraibi", "mar dei Caraibi"),
    "English Channel": ("Manica", "Mancha"),
    "Laptev Sea": ("mer des Laptev",),  # (the French say both)
    "Baffin Bay": ("baie de Baffin",),
}
_GENERIC = ("mer ", "ocean ", "oceano ", "mar ", "mare ", "la ")  # folded, before a sea's own name
_LINKS = {"du", "de", "des", "d", "of", "del", "dei", "della", "do", "da", "das", "dos", "di", "degli"}


def water_keys(all_names: list[str]) -> set[str]:
    """A sea's names as a lesson writes them, short: without "mer", "océan", "mar", "oceano"
    ahead or "Sea", "Ocean" behind ("Méditerranée", "Atlantique", "Pacific"), unless what is
    left starts with a link ("mer du Nord"), and WATER_NAMES'."""
    keys = set()
    for name in all_names:
        key = fold(name)
        for generic in _GENERIC:
            rest = key.removeprefix(generic)
            if rest != key and rest and rest.split()[0] not in _LINKS:
                keys.add(rest)
        for generic in (" ocean", " sea"):
            if key.endswith(generic) and key != generic.strip():
                keys.add(key.removesuffix(generic))
        keys |= {fold(n) for n in WATER_NAMES.get(name, ())}
    return keys


# Folded words that say a water is a lake, a lagoon or a reservoir: a name with one is no bare name
_LAKE_WORDS = {
    *("lac", "lacs", "lake", "lakes", "lago", "laghi", "lagos", "lagoa", "laguna", "lagune", "lagoon"),
    *("ozero", "see", "embalse", "presa", "represa", "barrage", "reservoir", "mer", "sea", "mar", "loch", "lough"),
}
# Folded, ahead of a lake's own name, as the page's languages write it: « lac Tchad », « lac de
# Constance », « lac d'Annecy », « lago di Garda », « lago de Maracaibo »
_LAKE_AHEAD = ("lac ", "lac de ", "lake ", "lago ", "lago de ", "lago di ")


def lake_keys(all_names: list[str]) -> set[str]:
    """A lake's names as a lesson writes them: Natural Earth names most lakes bare in the
    page's languages (« Tchad », « Victoria », « Garde »), a lesson with their word for lake
    (« lac Tchad », « lac de Garde », « lago di Garda », « Lake Victoria », « Victoriasee »). A
    name with that word already is kept as it is: its other names give it bare, and one
    stripped would be another lake's (Natural Earth's « Lac Dongting » for Dongping)."""
    keys = set()
    for name in all_names:
        key = fold(name)
        if not key or set(key.split()) & _LAKE_WORDS or key.endswith("see"):
            continue
        keys |= {ahead + key for ahead in _LAKE_AHEAD}
        if key[0] in "aeiouyh":
            keys |= {f"lac d {key}", f"lago d {key}"}
        keys |= {f"{key} lake", f"{key}see"}
    return keys


PASSAGE_NEAR = 10  # degrees: a passage's point this near a water of the same name's area is that water


def waters(marine: dict, lakes: dict, passages: list | None = None) -> list:
    """The seas, gulfs, straits and lakes (Natural Earth's), then the passages (PASSAGES) it
    lacks: a point each ("r" empty), with the canals' names (CANALS) when it is one."""
    out = []
    for feature in marine["features"] + lakes["features"]:
        p = feature["properties"]
        own = (p.get("name") or "").strip()
        drawn = area_of(shape(feature["geometry"])) if own and feature["geometry"] else {}
        if drawn:
            lake = feature in lakes["features"]  # drawn over the land, not under it
            water = named(names(p, own, p.get("namealt") or "", p.get("name_alt") or ""), drawn | {"lake": lake})
            water["k"] = sorted(set(water["k"]) | water_keys(water["n"]) | (lake_keys(water["n"]) if lake else set()))
            out.append(tagged(water, in_languages(p)))
    canals = {fold(n): canal_names for canal_names, _ in CANALS for n in canal_names}
    for passage in passages or []:
        more = [n for found in passage["n"] if fold(found) in canals for n in canals[fold(found)]]
        all_names = list(dict.fromkeys([*passage["n"], *more]))
        keys = {fold(n) for n in all_names}
        x, y = passage["xy"]
        near = PASSAGE_NEAR * SCALE
        at = [round(x * SCALE), round(y * SCALE)]
        same = [
            w
            for w in out
            if not w["lake"]
            and keys & set(w["k"])
            and w["b"][0] - near <= at[0] <= w["b"][2] + near
            and w["b"][1] - near <= at[1] <= w["b"][3] + near
        ]
        if same:
            for w in same:
                w["n"] = list(dict.fromkeys([*w["n"], *all_names]))
                w["k"] = sorted(set(w["k"]) | keys | water_keys(all_names))
                # (its names in the languages Natural Earth lacks: Wikidata's)
                indices = w.get("ln", [-1] * len(CLDR_LANGUAGES))
                given = {lang: w["n"][i] for lang, i in zip(CLDR_LANGUAGES, indices, strict=True) if i >= 0}
                tagged(w, given, passage.get("l", {}))
            continue
        water = named(all_names, {"b": [*at, *at], "r": [], "at": [at], "lake": False})
        water["k"] = sorted(set(water["k"]) | water_keys(all_names))
        out.append(tagged(water, passage.get("l", {})))
    return out


def lake_rings(lakes: dict) -> list:
    """Every map's lakes (Geneva's, the Great Lakes): drawn as water, nothing more; a
    reservoir's year ("y"): a past map before it doesn't draw it; one smaller than the atlas's
    grid, none."""
    drawn = [(area_of(shape(f["geometry"])), f) for f in lakes["features"] if f["geometry"]]
    return [
        lake | ({"y": f["properties"]["_year"]} if f["properties"].get("_year") else {}) for lake, f in drawn if lake
    ]


REGIONS_FILE = ROOT / "tools" / "atlas-regions.json"  # what Wikidata gave for the regions' codes, kept
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"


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
    union = shapely.union_all(simple)
    polygons = sorted((g for g in parts(union) if g.geom_type == "Polygon"), key=lambda g: -g.area)
    kept = [g for g in polygons if g.area >= (3 * detail) ** 2] or polygons[:1]
    rings = one_side([ring for g in kept for ring in on_grid(g)])
    return [ints(r) for r in rings if len(r) >= 3]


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


# The sea ways (ways.cbor): what a map's routes go by. Nodes off the coasts and over the open
# sea, each joined to the nearest it sees (no land between) in each direction; a sea route is
# the shortest way through them, found when the map is drawn (lib.typ)
SEA_ISLAND = 0.05  # square degrees: a smaller island is no obstacle (a route may cross Malta)
SEA_OFF = 0.25  # degrees: a node this far off a coast's corner, in the middle of a channel narrower
SEA_CORNERS = 0.1  # degrees: the coasts simplified this much, their corners kept as nodes
SEA_GRID = 8  # degrees between the open sea's nodes
SEA_CONES = 12  # directions a node is joined in: the nearest it sees in each
SEA_SEEN = 10  # nodes tried in each direction, the nearest first
SEA_PORT = 1  # degrees: a city this near a coast is a port, a country's or an island's nodes this near it
SEA_PASSAGE = 5  # degrees: a passage's point (a strait at sea, the Drake Passage) by its nearest node this near
# The canals a route may go through, only when it names them (Vasco da Gama never did): their
# names, and their ends as the atlas's cities (by their English name, folded) and countries
CANALS = [
    (
        ("canal de Suez", "Suez Canal", "Sueskanal", "Suezkanal", "canale di Suez"),
        (("EGY", "port said"), ("EGY", "suez")),
    ),
    (
        ("canal de Panama", "Panama Canal", "Panamakanal", "canale di Panama", "canal de Panamá"),
        (("PAN", "colon"), ("PAN", "panama")),
    ),
]
CAPES = "ne_10m_geography_regions_points.geojson"  # capes (Good Hope, Horn) as points, named in many languages


def _east(dx):
    """A longitude's difference, the short way round (the Pacific crossed, not the world)."""
    return (dx + 180) % 360 - 180


NAME_INSIDE = 0.6  # a country's name point: among its points this far inside, of its farthest's


def name_point(land):
    """Where a land's name goes: of its points nearly as far inside as its farthest (NAME_INSIDE
    of it), the nearest its middle. The farthest alone jumps from one wide part to another as
    a coast changes a little (Ukraine's, its land less the Dnieper's reservoirs, to its west;
    Italy's, less its lakes, into a frame on Corsica)."""
    deepest = polylabel(land, tolerance=0.05)
    far = shapely.distance(deepest, land.exterior)
    middle = land.centroid
    x0, y0, x1, y1 = land.bounds
    step = max(far / 2, 0.05)
    grid = shapely.points(
        [
            (x0 + i * step, y0 + j * step)
            for i in range(int((x1 - x0) / step) + 1)
            for j in range(int((y1 - y0) / step) + 1)
        ]
    )
    shapely.prepare(land)
    inside = grid[shapely.contains(land, grid)]
    deep = inside[shapely.distance(inside, land.boundary) >= NAME_INSIDE * far] if len(inside) else inside
    if not len(deep):
        return deepest
    return min(deep, key=lambda q: q.distance(middle))


def seaways(world: dict, marine: list, relief: list, points: dict, *layers: dict) -> dict:
    """The sea ways: the nodes ("p"), each one's neighbours and how far ("a": node, distance,
    …, in hundredths of a degree, a degree of longitude shortened by its latitude's cosine);
    for each city a port ("cities": where it meets the sea, then its nodes, or null), for each
    country its point (polylabel's) and the nodes off its coast, for each water ("waters",
    waters.cbor's order) and each island, peninsula or coast ("reliefs") the nodes in or by
    it, the capes, the canals (CANALS). With the past's `layers` (each a year's states), each
    state's nodes off its coast too, as a country's ("past": by year, then by code; the
    history package's, out of ways.cbor)."""
    land = land_of([ring for c in world["countries"].values() for ring in c["r"]])
    closed = closed_passages(marine, land)
    obstacles = sea_obstacles(land, closed)
    sea = sea_land(obstacles)
    # (each water's area: none for a lake, nor for a passage's point)
    water_areas = [None if w["lake"] or not w["r"] else land_of(w["r"]) for w in marine]
    nodes, adjacent, joined = sea_edges(sea, sea_nodes(sea, obstacles, marine, water_areas), closed)
    node_points = shapely.points(nodes)
    ways = SeaNodes(nodes, np.array(nodes), node_points, shapely.STRtree(node_points))
    countries = country_ways(world, sea, ways)
    # A past year's states: the nodes off their coasts, as today's countries' (a sea route from
    # France in 1914); none for a state with no coast (Switzerland)
    past = {str(layer["year"]): state_ways(layer, sea, ways) for layer in layers}
    cities = ports(sea, ways, [(c["x"] / SCALE, c["y"] / SCALE) for c in world["cities"]])
    waters_nodes = water_ways(marine, water_areas, ways)
    reliefs_nodes = [by(sea, ways, land_of(r["r"]))[0] if r["c"] == "land" else [] for r in relief]
    capes = cape_ways(points, sea, ways)
    canals = canal_ways(world, cities)
    return {
        "p": [[round(x * SCALE), round(y * SCALE)] for x, y in nodes],
        "a": adjacent,
        "cities": cities,
        "countries": countries,
        "waters": waters_nodes,
        "reliefs": reliefs_nodes,
        "capes": capes,
        "canals": canals,
        "joined": joined,
    } | ({"past": past} if layers else {})


def closed_passages(marine: list, land) -> list:
    """The passages the land closes (`seaways`), each its water's two largest pieces."""
    # The passages the land closes: a strait narrower than the atlas's hundredth of a degree, its
    # shores joined by their points' rounding (the Bosporus, some 700 m wide at 1:10m: the Black
    # Sea a lake, Odessa inland). A passage (PASSAGES) whose water the land cuts in pieces: the
    # sea beyond it kept a sea (not a lake filled), its two largest pieces joined (sea_edges)
    passage_names = {fold(n) for english, more in PASSAGES for n in (english, *more)}
    closed = []
    for w in marine:
        if w["lake"] or not w["r"] or not any(fold(n) in passage_names for n in w["n"]):
            continue
        water = land_of(w["r"])
        pieces = sorted((g for g in parts(water.difference(land)) if g.geom_type == "Polygon"), key=lambda g: -g.area)
        if len(pieces) >= 2 and pieces[1].area >= water.area * 0.05:
            closed.append(pieces[:2])
    return closed


def sea_obstacles(land, closed: list) -> list:
    """The land's polygons the sea ways go round (SEA_ISLAND at least), their holes a closed
    passage leads into kept."""
    beyond = [piece for pair in closed for piece in pair]

    def open_sea_holes(g) -> list:
        """A land's holes a closed passage leads into (the Black Sea): seas, not lakes."""
        return [hole for hole in g.interiors if any(shapely.Polygon(hole).intersects(p) for p in beyond)]

    return [
        shapely.Polygon(g.exterior, open_sea_holes(g))
        for g in parts(land)
        if g.geom_type == "Polygon" and g.area >= SEA_ISLAND
    ]


class SeaLand(NamedTuple):
    """The land the sea ways go round (`sea_land`): on a cylinder, prepared (`wrapped`), its
    boundary (`coastline`), its coasts in short lines (`coasts`) and their STRtree (`tree`)."""

    wrapped: Any
    coastline: Any
    coasts: list
    tree: Any


class SeaNodes(NamedTuple):
    """The sea ways' nodes once joined (`sea_edges`): their points in degrees (`nodes`), as an
    array (`xy`), as shapely's points (`points`) and in an STRtree of them (`tree`: an area's
    near nodes found among those around it, not all the world's)."""

    nodes: list
    xy: Any
    points: Any
    tree: Any


def sea_land(obstacles: list) -> SeaLand:
    """The obstacles on a cylinder, their coasts cut in short lines (`SeaLand`)."""
    whole = shapely.union_all(obstacles)
    # The land on a cylinder: a way across the 180th meridian sees what lies beyond
    wrapped = shapely.union_all([shapely.affinity.translate(whole, dx) for dx in (-360, 0, 360)])
    shapely.prepare(wrapped)
    coasts = [
        shapely.LineString(cs[i : i + 17])
        for g in parts(wrapped)
        for ring in (g.exterior, *g.interiors)
        for cs in [list(ring.coords)]
        for i in range(0, len(cs) - 1, 16)
    ]
    return SeaLand(wrapped, wrapped.boundary, coasts, shapely.STRtree(coasts))


def blocked(sea: SeaLand, segments: list) -> "np.ndarray":
    """Whether each segment ((x, y), (x, y)) crosses a coast."""
    out = np.zeros(len(segments), bool)
    if segments:
        out[sea.tree.query(shapely.linestrings(segments), predicate="intersects")[0]] = True
    return out


def across(sea: SeaLand, rays: list) -> "np.ndarray":
    """How far each ray (x, y, its direction) goes over the sea, up to 2 SEA_OFF (inf)."""
    eps = 0.005
    lines = shapely.linestrings(
        [[(x + nx * eps, y + ny * eps), (x + nx * 2 * SEA_OFF, y + ny * 2 * SEA_OFF)] for x, y, nx, ny in rays]
    )
    far = np.full(len(rays), np.inf)
    ray_i, coast_i = sea.tree.query(lines, predicate="intersects")
    if len(ray_i):
        hits = shapely.intersection(lines[ray_i], np.array(sea.coasts, dtype=object)[coast_i])
        np.minimum.at(far, ray_i, shapely.distance(shapely.points([rays[i][:2] for i in ray_i]), hits))
    return far


def outward(g) -> list:
    """A polygon's points, each with its direction away from it, and whether it is a corner."""
    ring = list(g.exterior.coords)[:-1]
    if not g.exterior.is_ccw:
        ring = ring[::-1]
    out = []
    for i in range(len(ring)):
        (x0, y0), (x1, y1), (x2, y2) = ring[i - 1], ring[i], ring[(i + 1) % len(ring)]
        la, lb = math.hypot(x1 - x0, y1 - y0) or 1, math.hypot(x2 - x1, y2 - y1) or 1
        nx, ny = (y1 - y0) / la + (y2 - y1) / lb, -(x1 - x0) / la - (x2 - x1) / lb
        length = math.hypot(nx, ny)
        if length > 1e-9:
            out.append((x1, y1, nx / length, ny / length, (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1) < 0))
    return out


def inward(g) -> list:
    """A sea's points within a land (its hole: the Black Sea), each with its direction into
    it, and whether it is a corner (the sea inside: outward's turned round)."""
    return [(x, y, -nx, -ny, not corner) for x, y, nx, ny, corner in outward(g)]


def sea_nodes(sea: SeaLand, obstacles: list, marine: list, water_areas: list) -> list:
    """The sea ways' nodes, in degrees: off the coasts' corners, in the channels, in the open
    sea, one a cell, and in each water no other is in."""
    # (the seas a land holds, a closed passage's: their coasts as the others')
    held_seas = [shapely.Polygon(hole) for g in obstacles for hole in g.interiors]
    found = []
    # The coasts' corners, a little off (less where the water is narrower)
    corners = [
        p[:4]
        for g in obstacles
        if g.simplify(SEA_CORNERS).geom_type == "Polygon"
        for p in outward(g.simplify(SEA_CORNERS))
        if p[4]
    ] + [
        p[:4]
        for g in held_seas
        if g.simplify(SEA_CORNERS).geom_type == "Polygon"
        for p in inward(g.simplify(SEA_CORNERS))
        if p[4]
    ]
    for (x, y, nx, ny), h in zip(corners, across(sea, corners), strict=True):
        found.append((x + nx * min(SEA_OFF, h / 2), y + ny * min(SEA_OFF, h / 2), False))
    # The channels narrower than 2 SEA_OFF (a strait, the Bosporus): a node in their middle
    shores = [p[:4] for g in obstacles for p in outward(g)] + [p[:4] for g in held_seas for p in inward(g)]
    for (x, y, nx, ny), h in zip(shores, across(sea, shores), strict=True):
        if h < 2 * SEA_OFF:
            found.append((x + nx * h / 2, y + ny * h / 2, True))
    kept = ~shapely.contains(sea.wrapped, shapely.points([(x, y) for x, y, _ in found]))
    found = [f for f, k in zip(found, kept, strict=True) if k]
    # The open sea, a degree from any coast at least
    grid = []
    for y in range(-76, 84, SEA_GRID):
        step = SEA_GRID / max(math.cos(math.radians(y)), 0.25)
        grid += [(-180 + i * step, y) for i in range(math.ceil(360 / step))]
    open_sea = shapely.distance(sea.wrapped, shapely.points(grid)) > 1
    found += [(x, y, False) for (x, y), k in zip(grid, open_sea, strict=True) if k]
    # One node a cell, smaller in the channels; where ways.cbor keeps it (to its hundredth of a
    # degree: what is seen from there is seen from where it is drawn), off the land still
    nodes, seen = [], set()
    for x, y, narrow in found:
        cell = 0.08 if narrow else 0.3
        key = (narrow, round(_east(x) / cell), round(y / cell))
        if key not in seen:
            seen.add(key)
            nodes.append((round(_east(x) * SCALE) / SCALE, round(y * SCALE) / SCALE))
    nodes = [
        n for n, inland in zip(nodes, shapely.contains(sea.wrapped, shapely.points(nodes)), strict=True) if not inland
    ]

    # Each sea, strait or gulf with a node in it (a strait narrower than the channels' cells,
    # the Bosporus): its name's place
    # (a passage's point, no area: its nearest node, water_ways)
    for w, area in zip(marine, water_areas, strict=True):
        if area is not None and w["at"] and not shapely.contains(area, shapely.points(nodes)).any():
            x, y = w["at"][0][0] / SCALE, w["at"][0][1] / SCALE
            if not sea.wrapped.contains(shapely.Point(x, y)):
                nodes.append((round(_east(x) * SCALE) / SCALE, y))
    return nodes


def toward(sea: SeaLand, nodes: list, sources: list, limit: float = 60) -> list:
    """For each point, the nodes it sees, the nearest in each direction: (node, distance)."""
    nodes_xy = np.array(nodes)
    segments, meta = [], []
    for i, (x, y) in enumerate(sources):
        dx = _east(nodes_xy[:, 0] - x)
        ex, ey = dx * np.cos(np.radians((nodes_xy[:, 1] + y) / 2)), nodes_xy[:, 1] - y
        d = np.hypot(ex, ey)
        cone = ((np.arctan2(ey, ex) + math.pi) / (2 * math.pi) * SEA_CONES).astype(int) % SEA_CONES
        counts = [0] * SEA_CONES
        for j in np.argsort(d)[:500]:
            if d[j] > limit:
                break
            if d[j] > 1e-9 and counts[cone[j]] < SEA_SEEN:
                counts[cone[j]] += 1
                segments.append([(x, y), (x + dx[j], nodes_xy[j, 1])])
                meta.append((i, int(j), int(cone[j]), float(d[j])))
    best: dict = {}
    for (i, j, c, d), b in zip(meta, blocked(sea, segments), strict=True):
        if not b and ((i, c) not in best or d < best[(i, c)][1]):
            best[(i, c)] = (j, d)
    out: list = [[] for _ in sources]
    for (i, _), (j, d) in sorted(best.items()):
        out[i].append((j, d))
    return out


def apart(a, b) -> float:
    """How far two points are, as the sea ways measure it (a degree of longitude shortened)."""
    return math.hypot(_east(b[0] - a[0]) * math.cos(math.radians((a[1] + b[1]) / 2)), b[1] - a[1])


def sea_edges(sea: SeaLand, nodes: list, closed: list) -> tuple[list, list, list]:
    """The nodes joined to the others (renumbered), each one's neighbours and how far
    (ways.cbor's "a"), the closed passages' ways through (its "joined")."""
    edges = {}
    for i, seen_from in enumerate(toward(sea, nodes, nodes)):
        for j, d in seen_from:
            edges[(min(i, j), max(i, j))] = d

    # A closed passage's two pieces joined: each its nearest node that sees it, a way through
    # (over the land the map draws: ways.cbor's "joined", as a canal's)
    joined = []
    for pair in closed:
        ends = []
        for piece in pair:
            q = piece.representative_point()
            near = sorted(range(len(nodes)), key=lambda j: apart(nodes[j], (q.x, q.y)))[:SEA_SEEN]
            free = [j for j, b in zip(near, blocked(sea, [[nodes[j], (q.x, q.y)] for j in near]), strict=True) if not b]
            if free:
                ends.append(free[0])
        if len(ends) == 2 and ends[0] != ends[1]:
            edges[(min(ends), max(ends))] = apart(nodes[ends[0]], nodes[ends[1]])
            joined.append((min(ends), max(ends)))
    # The nodes joined to the others only (an island's bay seeing nothing left out)
    linked = sorted({i for pair in edges for i in pair})
    number = {old: new for new, old in enumerate(linked)}
    joined = [[number[i], number[j]] for i, j in joined]
    nodes = [nodes[i] for i in linked]
    adjacent: list = [[] for _ in nodes]
    for (i, j), d in sorted(edges.items()):
        adjacent[number[i]] += [number[j], round(d * SCALE)]
        adjacent[number[j]] += [number[i], round(d * SCALE)]
    return nodes, adjacent, joined


def port(sea: SeaLand, xy: tuple[float, float]) -> list | None:
    """Where a place by the sea meets it (off its coast), then the nodes seen from there."""
    point = shapely.Point(xy)
    if sea.wrapped.contains(point):
        coast = shapely.ops.nearest_points(sea.wrapped.boundary, point)[0]
        far = coast.distance(point)
        if far > SEA_PORT:
            return None
        ux, uy = (coast.x - point.x) / (far or 1), (coast.y - point.y) / (far or 1)
        xy = (coast.x + ux * 0.02, coast.y + uy * 0.02)
    return [round(xy[0] * SCALE), round(xy[1] * SCALE)]


def ports(sea: SeaLand, ways: SeaNodes, places: list) -> list:
    at = [port(sea, xy) for xy in places]
    starts = [(x / SCALE, y / SCALE) for x, y in (a for a in at if a)]
    seen_from = iter(toward(sea, ways.nodes, starts, limit=10))
    out = []
    for a in at:
        if a is None:
            out.append(None)
            continue
        seen = [j for j, _ in next(seen_from)]
        if not seen:  # in a river's mouth narrower than the nodes see: the nearest nodes
            x, y = a[0] / SCALE, a[1] / SCALE
            d = np.hypot(_east(ways.xy[:, 0] - x) * math.cos(math.radians(y)), ways.xy[:, 1] - y)
            seen = [int(j) for j in np.argsort(d)[:3] if d[j] <= SEA_PORT]
        out.append([*a, *seen] if seen else None)
    return out


def by(sea: SeaLand, ways: SeaNodes, area) -> tuple[list[int], list | None]:
    """The nodes within SEA_PORT of an area (a country, an island), no port; none there (an
    island in the open sea, the nodes a few degrees off: Guam, Réunion), a port off its
    coast, as a city's, and the nodes seen from there. An area with no coast (Switzerland):
    neither."""
    found = sorted(int(i) for i in ways.tree.query(area, predicate="dwithin", distance=SEA_PORT))
    if found:
        return found, None
    points = [(x, y) for g in parts(area) if g.geom_type == "Polygon" for x, y in g.exterior.coords[:-1]]
    # (its points on the coast, or at sea: an island too small to be in the seaways' way)
    at = shapely.points(points) if points else np.array([])
    on_coast = shapely.dwithin(at, sea.coastline, 0.02) | ~shapely.contains(sea.wrapped, at) if points else []
    coast = [q for q, c in zip(points, on_coast, strict=True) if c]
    # (a few points round it, its sides: the port the one seeing the most)
    seen = [p for p in ports(sea, ways, coast[:: max(1, len(coast) // 8)]) if p]
    if not seen:
        return [], None
    return sorted({j for p in seen for j in p[2:]}), max(seen, key=len)


def coastal(sea: SeaLand, area, others: list) -> bool:
    """Whether a land (a country, a past state) has a coast: its outline on the sea ways' land's
    (the land a lake, the Caspian, is filled in: no coast), or that far from it across land no
    other state holds (a strip of the coast left to none, narrower than SLIVER twice: French
    Senegal's in 1866), or itself at sea (an island too small to be in the sea ways' way).
    Never how near the sea it is: Austria, some 50 km from the Gulf of Trieste, has no coast;
    Monaco's, Bosnia's at Neum, Jordan's at Aqaba, a few kilometres, are coasts. `others` the
    other states (of today, or of the same year)."""
    if not shapely.covers(sea.wrapped, area):
        return True
    near = sea.tree.query(area, predicate="dwithin", distance=2 * SLIVER)
    if not len(near):
        return False
    x0, y0, x1, y1 = area.bounds
    # (the coast another holds, to a tenth of the data's hundredth of a degree: a neighbour's
    # coast its own, never this one's)
    held = [shapely.clip_by_rect(o, x0 - 1, y0 - 1, x1 + 1, y1 + 1) for o in others]
    free = shapely.union_all([sea.coasts[i] for i in near]).difference(shapely.union_all(held).buffer(0.1 / SCALE))
    return not free.is_empty and shapely.distance(area, free) <= 2 * SLIVER


def coastal_areas(sea: SeaLand, areas: dict) -> set:
    """The codes of the areas (`areas`: each code's land) with a coast (`coastal`)."""
    codes = list(areas)
    tree = shapely.STRtree([areas[c] for c in codes])
    return {
        code
        for code in codes
        if coastal(
            sea,
            areas[code],
            [
                areas[codes[j]]
                for j in tree.query(areas[code], predicate="dwithin", distance=2 * SLIVER)
                if codes[j] != code
            ],
        )
    }


def country_ways(world: dict, sea: SeaLand, ways: SeaNodes) -> dict:
    """Each country's point and the nodes off its coast (`seaways`' "countries")."""
    # Countries: where a route or a flow from them is drawn from (their largest part's
    # inmost point), the nodes off their coast
    countries = {}
    # (the lakes a map draws: a country's point, where its name goes, never on one of them: the
    # Dnieper's reservoirs, at 1:10m, took Ukraine's name off a map of Europe)
    drawn_lakes = land_of([r for lake in world.get("lakes", []) for r in lake.get("r", [])])
    areas = {code: shapely.union_all(ring_shapes(c["r"])) for code, c in world["countries"].items()}
    # (a country with no coast, none: within SEA_PORT of the sea's nodes is no coast, Austria's)
    by_sea = coastal_areas(sea, areas)
    for code, c in sorted(world["countries"].items()):
        shapes = ring_shapes(c["r"])
        polygons = [g for s in shapes for g in parts(s) if g.geom_type == "Polygon"]
        if not polygons:
            raise ValueError(f"{code}: no land in its outline ({len(c['r'])} rings: {str(c['r'])[:300]})")
        largest = max(polygons, key=lambda g: g.area)
        dry = [g for g in parts(largest.difference(drawn_lakes)) if g.geom_type == "Polygon"]
        inmost = name_point(max(dry, key=lambda g: g.area) if dry else largest)
        seen, way_in = by(sea, ways, areas[code]) if code in by_sea else ([], None)
        countries[code] = {"at": [round(inmost.x * SCALE), round(inmost.y * SCALE)], "s": seen}
        if way_in:  # (an island in the open sea: routes go to it)
            countries[code]["p"] = way_in
    return countries


def state_ways(layer: dict, sea: SeaLand, ways: SeaNodes) -> dict:
    """A past year's states, each the nodes off its coast (`seaways`' "past")."""
    states = {}
    shapes = {code: ring_shapes(c["r"]) for code, c in layer["countries"].items()}
    areas = {code: shapely.union_all(s) for code, s in shapes.items() if s}
    by_sea = coastal_areas(sea, areas)
    for code in sorted(layer["countries"]):
        seen, way_in = by(sea, ways, areas[code]) if code in by_sea else ([], None)
        if seen:
            states[code] = {"s": seen} | ({"p": way_in} if way_in else {})
    return states


def water_ways(marine: list, water_areas: list, ways: SeaNodes) -> list:
    """Each water's nodes, in waters.cbor's order (`seaways`' "waters")."""
    waters_nodes = []
    for w, area in zip(marine, water_areas, strict=True):
        inside = [] if area is None else [int(i) for i in np.flatnonzero(shapely.contains(area, ways.points))]
        # A strait narrower than the coasts drawn (Gibraltar's at this scale), a passage's point:
        # the nearest node within SEA_PORT (none for a sea within the land, the Caspian: no way
        # by sea goes there)
        if not w["lake"] and not inside and w["at"]:
            x, y = w["at"][0][0] / SCALE, w["at"][0][1] / SCALE
            d = np.hypot(_east(ways.xy[:, 0] - x) * math.cos(math.radians(y)), ways.xy[:, 1] - y)
            inside = [int(np.argmin(d))] if d.min() <= (SEA_PORT if w["r"] else SEA_PASSAGE) else []
        waters_nodes.append(inside)
    return waters_nodes


def cape_ways(points: dict, sea: SeaLand, ways: SeaNodes) -> list:
    """The capes by the sea, each its port (`seaways`' "capes")."""
    capes = []
    cape_features = [f for f in points["features"] if f["properties"]["featurecla"] == "cape"]
    at_sea = ports(sea, ways, [tuple(f["geometry"]["coordinates"]) for f in cape_features])
    for f, at in zip(cape_features, at_sea, strict=True):
        p = f["properties"]
        if at:
            all_names = names(p, p["name"], p.get("name_alt") or "")
            x, y = f["geometry"]["coordinates"]
            cape = named(all_names, {"x": round(x * SCALE), "y": round(y * SCALE), "s": at})
            capes.append(tagged(cape, in_languages(p)))
    return capes


def canal_ways(world: dict, cities: list) -> list:
    """The canals (CANALS), each its ends' ports and places (`seaways`' "canals")."""
    by_name = {(c["c"], k): i for i, c in enumerate(world["cities"]) for k in c["k"]}
    canals = []
    for canal_names, ends in CANALS:
        at = [world["cities"][by_name[end]] for end in ends]
        canals.append(
            named(
                list(canal_names),
                {"ends": [cities[by_name[end]] for end in ends], "xy": [[c["x"], c["y"]] for c in at]},
            )
        )
    return canals


# What each archive ships beside its data: its lib.typ, its README.md, its LICENSE (the repository's: MIT), its
# NOTICE (which file is under what), the licences' texts its data's sources ask to go with them
# (LICENSE-CLDR: CLDR_LICENCE's), committed
# in its folder; the present's code, internal.typ and the files it imports (in their order)
PRESENT_CODE = (
    "data.typ",
    "geometry.typ",
    "names.typ",
    "find.typ",
    "ways.typ",
    "read.typ",
    "frame.typ",
    "labels.typ",
    "draw.typ",
    "around.typ",
    "internal.typ",
)
SHIPPED = {
    PRESENT: ("lib.typ", *PRESENT_CODE, "README.md", "NOTICE", "LICENSE-CLDR", "icons.json", "LICENSE-Maki"),
    PAST: ("lib.typ", "internal.typ", "README.md", "NOTICE", "LICENSE-CC-BY-4.0", "LICENSE-CC-BY-3.0-IGO"),
}


def check_packages() -> None:
    """The two packages at one version, the past's lib.typ importing the present's at it."""
    for name, toml in TOMLS.items():
        package = tomllib.loads(toml)["package"]
        if (package["name"], package["version"]) != (name, VERSION):
            raise SystemExit(f"{name}'s typst.toml: {package['name']} {package['version']}, not {name} {VERSION}")
    lib = "".join((PACKAGES[PAST] / f).read_text(encoding="utf-8") for f in ("lib.typ", "internal.typ"))
    imported = set(re.findall(rf'"@preview/{PRESENT}:([\d.]+)"', lib))
    if imported != {VERSION}:
        raise SystemExit(
            f"{PAST}'s lib.typ and internal.typ import {PRESENT} {', '.join(sorted(imported))}, not {VERSION}"
        )


def write_archive(path: Path, contents: dict[str, str | bytes]) -> None:
    """A package's archive (its files' text or bytes): gzip's header without a date (mtime=0),
    as the files': the same sources, the same archive."""
    with (
        path.open("wb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as packed,
        tarfile.open(fileobj=packed, mode="w") as tar,
    ):
        for name, content in contents.items():
            data = content.encode() if isinstance(content, str) else content
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            tar.addfile(info, io.BytesIO(data))


def shipped(name: str) -> dict[str, str]:
    """A package's own files, its typst.toml first."""
    licence = (ROOT / "LICENSE").read_text(encoding="utf-8")
    files = {file: (PACKAGES[name] / file).read_text(encoding="utf-8") for file in SHIPPED[name]}
    return {"typst.toml": TOMLS[name], "LICENSE": licence, **files}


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


def coarsen(countries: dict) -> dict[str, list]:
    """Each country's outline at a wide frame's scale (a continent or the world, where the
    map's lib draws it; in a file of their own, coarse.cbor or borders/<year>-coarse.cbor,
    read only by such a map), as cartography generalises by scale (Natural Earth's 1:110m beside its
    1:50m, a web map's tiles by zoom): the countries simplified together, a border two share
    simplified once (shapely's coverage simplification: neighbours stay joined), the islands
    too small to see at that scale left out but a country's largest. A far part ("t") keeps
    its own outline only: it overlaps its holder's, and an inset magnifies it."""
    codes = [code for code, c in countries.items() if "t" not in c and c.get("r")]
    shapes = []
    for code in codes:
        made = shapely.make_valid(
            shapely.MultiPolygon([shapely.Polygon(r) for r in countries[code]["r"] if len(r) >= 3])
        )
        shapes.append(
            shapely.union_all([g for g in shapely.get_parts(made) if g.geom_type in ("Polygon", "MultiPolygon")])
        )
    simple = simplified_together(shapes, COARSE_TOLERANCE * SCALE, grid=1)  # (in the grid's units)
    speck = COARSE_SPECK * SCALE * SCALE
    coarse = {}
    for code, g in zip(codes, simple, strict=True):
        parts = sorted(
            (p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and not p.is_empty), key=lambda p: -p.area
        )
        rings = []
        for i, part in enumerate(parts):
            if i > 0 and part.area < speck:
                continue
            ring = [[round(x), round(y)] for x, y in part.exterior.coords[:-1]]
            ring = [q for j, q in enumerate(ring) if j == 0 or q != ring[j - 1]]
            if len(ring) >= 3 and area(ring) != 0:
                rings.append(ring)
        if rings and sum(len(r) for r in rings) < sum(len(r) for r in countries[code]["r"]):
            coarse[code] = rings
    return coarse


def _whole_world(world: dict, areas_found: list, found_territories: dict, small: dict, admin1: dict) -> dict:
    """atlas.cbor: Natural Earth's countries, their far parts and small lands (outlined from the
    1:10m regions, refine_small), the world's parts."""
    world["areas"] = areas_found
    world["countries"] |= found_territories | small
    refine_small(world["countries"], admin1)
    return world


def _asked_states(ever: dict) -> dict[int, str]:
    """The states OHM is asked for on each layer's day, by their ids."""
    return {
        year: ",".join(str(r["id"]) for r in ever["elements"] if on(r["tags"], day))
        for year, (day, _, _) in LAYERS.items()
    }


def _state_items(ever: dict, fills: dict, *layers: dict) -> set[str]:
    """The Wikidata items of the states the layers draw, and FILLS_FILE's."""
    drawn = {r["id"] for data in layers for r in data["elements"]}
    found = {r["tags"]["wikidata"] for r in ever["elements"] if r["id"] in drawn and "wikidata" in r["tags"]}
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


def with_ways(layer: dict, ways: dict) -> dict:
    """A past layer as shipped: each state by the sea with its nodes off its coast ("s", sorted,
    stored as the first and each one's difference to the one before: some 130 KB the 20 layers,
    not 1.7 MB; find.typ's coast-nodes reads them back) and "p", a port off an island's coast,
    as ways.cbor's countries (seaways' "past")."""

    def own(entry: dict) -> dict:
        nodes = entry["s"]
        return entry | {"s": [b - a for a, b in zip([0, *nodes], nodes, strict=False)]}

    return layer | {
        "countries": {code: c | own(ways[code]) if code in ways else c for code, c in layer["countries"].items()}
    }


def _data(data) -> bytes:
    """A data file as a package ships it: CBOR (Typst's cbor reads it), some 45 % lighter than
    JSON's text unpacked (a few % once gzipped), a map drawn in the same time; what JSON held
    (its keys text, its tuples lists), the same values for the map."""
    return cbor2.dumps(json.loads(json.dumps(data, ensure_ascii=False)))


def delta(points: list) -> list[int]:
    """A ring or a line as a package stores it: flat, its first point, then each point's
    difference to the one before ([948, 4281, -3, -15, …]: a third lighter than the points
    themselves, gzip's a third too); lib.typ's unring reads it back."""
    out: list[int] = []
    x0 = y0 = 0
    for x, y in points:
        out += [x - x0, y - y0]
        x0, y0 = x, y
    return out


def undelta(flat: list[int]) -> list[list[int]]:
    """A ring or a line stored by delta, its points again (lib.typ's unring)."""
    out: list[list[int]] = []
    x = y = 0
    for i in range(0, len(flat), 2):
        x, y = x + flat[i], y + flat[i + 1]
        out.append([x, y])
    return out


def encoded(data, outlines: bool = False):
    """A data file as a package ships it: every place's rings ("r") and lines ("l") stored by
    delta, at any depth; `outlines`: a file of rings by code (coarse.cbor, borders' coarse)."""
    if outlines:
        return {code: [delta(ring) for ring in rings] for code, rings in data.items()}
    if isinstance(data, dict):
        return {
            k: [delta(p) for p in v] if k in ("r", "l") and isinstance(v, list) else encoded(v) for k, v in data.items()
        }
    if isinstance(data, list):
        return [encoded(v) for v in data]
    return data


def _outlines(data, outlines: bool = False) -> bytes:
    """A data file with outlines (atlas.cbor, rivers, reliefs, waters, regions, borders), as shipped."""
    return _data(encoded(data, outlines))


# How many numbers a past period's table of rings holds at most, as a multiple of its largest
# layer's own (a map of one year reads its period's table whole): at 3, four periods, Belgium in
# 1914 drawn in 1.16 s (1.12 with a file a layer, every ring in it); one table for the 20
# layers, 1.23 s, its archive 0.35 MB lighter
RING_TABLE = 3


def periods(rings: dict[int, list]) -> list[list[int]]:
    """The past's years cut in periods, each one table of its layers' rings (`rings`: each
    year's, encoded): a period takes the next year while its table's numbers stay within
    RING_TABLE times its largest layer's own; else that year starts the next."""
    numbers = lambda table: sum(len(r) for r in table)  # noqa: E731
    out: list[list[int]] = []
    table: set[tuple] = set()
    largest = 0
    for year in sorted(rings):
        own = {tuple(r) for r in rings[year]}
        largest = max(largest, numbers(own))
        if out and numbers(table | own) <= RING_TABLE * largest:
            out[-1].append(year)
            table |= own
        else:
            out.append([year])
            table, largest = own, numbers(own)
    return out


def indexed(rings: list, table: dict[tuple, int]) -> list[int]:
    """Rings as their indices in `table` (by their numbers), a ring it lacks added to it."""
    return [table.setdefault(tuple(r), len(table)) for r in rings]


def shared_rings(layers: dict[int, dict], kind: str = "") -> dict[str, dict | list]:
    """The past's layers as shipped (encoded): borders/<year><kind>.cbor, `kind` "" (a layer's
    states, each its rings "r") or "-coarse" (a layer's coarse outlines by code), each ring the
    index of its numbers in its period's table (`periods`), borders/rings-<first year><kind>.cbor,
    named in the file ("rings"): a ring the same in several years (a state's outline unchanged)
    stored once, 4,469 rings in the 20 layers, not 24,977. A layer's table holds its rings in
    arcs ({"arcs", "rings"}: `arced`), a border two states share, or a state's versions across
    the period, stored once (a coarse layer's table its rings, by delta: in arcs, a coarse
    outline's border is a few points, its arcs' own numbers more than they save). The
    history's `layer` and `coarse` (its internal.typ) put the rings back."""
    lists = (
        (lambda layer: layer.values())
        if kind
        else (lambda layer: [s.get("r", []) for s in layer["countries"].values()])
    )
    files: dict[str, dict | list] = {}
    for years in periods({year: [r for rs in lists(layer) for r in rs] for year, layer in layers.items()}):
        name = f"rings-{years[0]}{kind}"
        table: dict[tuple, int] = {}
        for year in years:
            layer = layers[year]
            if kind:
                shipped = {"rings": name, "countries": {code: indexed(rs, table) for code, rs in layer.items()}}
            else:
                countries = {
                    code: s | {"r": indexed(s["r"], table)} if "r" in s else s for code, s in layer["countries"].items()
                }
                shipped = {"rings": name} | layer | {"countries": countries}
            files[f"borders/{year}{kind}.cbor"] = shipped
        if kind:
            files[f"borders/{name}.cbor"] = [list(r) for r in table]
        else:
            arcs, refs = arced([undelta(list(r)) for r in table])
            files[f"borders/{name}.cbor"] = {"arcs": arcs, "rings": refs}
    return files


def arced(rings: list) -> tuple[list[list[int]], list[list[int]]]:
    """Rings (each its points, not closed) cut in arcs, TopoJSON's way, each arc stored once:
    (the arcs, each ring the arcs it is made of). Neighbours simplified together share their
    border's points (`simplified_together`), and a state's versions across years most of
    theirs: a ring is cut at its first point and wherever the rings passing by change (a
    point whose neighbours in one ring, or at one pass, are not those it has in another), so
    that a stretch two rings share is one arc, the same points, one ring going along it and
    the other back (~i: arc i backwards). Each arc's points by delta from the one before it, the first arc's first from
    (0, 0), each next arc's first from the last arc's last (they mostly follow each other).
    A ring again: its arcs' points one after the other, each arc's first (the last one's last)
    once, its last point (its first again) left out; the same points from the same one, the
    same way round (data.typ's arced)."""
    seen: dict[tuple, tuple] = {}
    junctions: set[tuple] = set()
    for ring in rings:
        points = [tuple(p) for p in ring]
        junctions.add(points[0])
        for i, p in enumerate(points):
            a, b = points[i - 1], points[(i + 1) % len(points)]
            if seen.setdefault(p, min((a, b), (b, a))) != min((a, b), (b, a)):
                junctions.add(p)
    found: dict[tuple, int] = {}
    arcs: list[list[int]] = []
    x0 = y0 = 0
    refs: list[list[int]] = []
    for ring in rings:
        points = [tuple(p) for p in ring]
        own: list[int] = []
        arc = [points[0]]
        for p in points[1:] + points[:1]:
            arc.append(p)
            if p not in junctions:
                continue
            key = tuple(arc)
            if key in found:
                own.append(found[key])
            elif key[::-1] in found:
                own.append(~found[key[::-1]])
            else:
                found[key] = len(arcs)
                own.append(len(arcs))
                flat: list[int] = []
                for x, y in arc:
                    flat += [x - x0, y - y0]
                    x0, y0 = x, y
                arcs.append(flat)
            arc = [p]
        refs.append(own)
    return arcs, refs


def arced_regions(data: dict) -> dict:
    """A country's regions as shipped (regions/<code>.cbor): their rings, units', groups' and
    the outline's (they tile the same land, each border shared), in arcs (`arced`), "arcs"
    holding them, each ring ("r") its arcs."""
    items = [*data["units"], *data["groups"], data["outline"]]
    arcs, refs = arced([r for item in items for r in item.get("r", [])])
    left = iter(refs)
    take = lambda item: item | {"r": [next(left) for _ in item["r"]]} if "r" in item else item  # noqa: E731
    return {
        "arcs": arcs,
        "units": [take(u) for u in data["units"]],
        "groups": [take(g) for g in data["groups"]],
        "outline": take(data["outline"]),
    }


def write_archives(packages: tuple) -> None:
    """Each package's archive (its name, its files' contents) written in TARGET, an older
    version's taken out, its size and its files' printed."""
    TARGET.mkdir(exist_ok=True)
    for name, contents in packages:
        for old in TARGET.glob(f"{name}-[0-9]*.tar.gz"):
            old.unlink()
        archive = TARGET / f"{name}-{VERSION}.tar.gz"
        write_archive(archive, contents)
        kb = lambda files: sum(len(c.encode() if isinstance(c, str) else c) for c in files) // 1024  # noqa: E731
        folders = ("regions/", "borders/")
        sizes = [f"{n} {kb([c])} KB" for n, c in contents.items() if not n.startswith(folders)]
        sizes += [f"{f} {kb(c for n, c in contents.items() if n.startswith(f))} KB" for f in folders]
        print(
            f"{archive.relative_to(ROOT)}: {archive.stat().st_size // 1024} KB, {len(contents)} files",
            f"({', '.join(sizes)})",
        )


# Set to "1" (the CI's workflows): every source from the release `sources`, never its server's
RELEASE_ONLY = "ATLAS_SOURCES_RELEASE_ONLY"


def sources_for(given: Path | None, bypass: bool = False) -> Sources:
    """Where a build keeps its sources: the folder given (by name), else none when `bypass`,
    else the machine's sources folder (keyed by what pins each), a source not kept looked for
    in the sources' release first; RELEASE_ONLY set, in it alone."""
    if given is not None:
        return Sources(given)
    if bypass:
        return Sources(None)
    folder = sources_folder()
    release = Release(folder, lambda url: fetch("", None, url))
    return Sources(folder, keyed=True, release=release, release_only=os.environ.get(RELEASE_ONLY) == "1")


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

    def source(name: str, url: str | None = None, query: str | None = None) -> Node:
        """A source, by what it holds: kept by `sources` (read again for each step reading it),
        else downloaded (or asked: Overpass's `query`), once, then kept."""
        pin = f"{OHM} {overpass_query(query)}" if query is not None else url or SOURCE + name
        path = sources.path(name, pin)
        # (an Overpass answer kept, by a build before this check or by hand: refused unless whole)
        read = overpass_checked if query is not None else json.loads
        if not (path and path.is_file()):
            ask = (lambda: overpass(overpass_query(query))) if query is not None else lambda: fetch(name, None, url)
            raw = sources.get(name, pin, ask)
            if not (path and path.is_file()):
                return cache.source(name, lambda: read(raw), hashlib.sha256(raw).hexdigest())
        assert path is not None
        return cache.source(name, lambda: read(path.read_bytes()), cache.file_key(path))

    files = (COUNTRIES, PLACES, RIVERS, RIVERS_EUROPE, RELIEFS, WATERS, LAKES, LAKES_10M, REGIONS, CAPES)
    files += (RIVERS_NORTH_AMERICA, RIVERS_AUSTRALIA, COUNTRIES_10M)
    with ThreadPoolExecutor() as pool:  # all at once
        (countries_50m, places, main_rivers, europe, relief, marine, lakes_50m, lakes_10m, admin1, capes,
         north_america, australia, countries_10m) = pool.map(source, files)  # fmt: skip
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
    all_reliefs = cache.step(reliefs, relief)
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

    def past_layers() -> dict:
        """Each layer's states: OHM's, and FILLS_FILE's for the land it leaves to none."""
        ever_query = 'rel["boundary"="administrative"]["admin_level"="2"];out tags;'
        ever = source("ohm-states.json", query=ever_query)
        asked = cache.step(_asked_states, ever)

        def layer(year: int) -> Node:
            name = f"ohm-{year}.json"
            return source(name, query=f"rel(id:{asked.get()[year]});out geom;")

        with ThreadPoolExecutor(max_workers=2) as pool:
            ohm = dict(zip(LAYERS, pool.map(layer, LAYERS), strict=True))
        # (their licences: each state's, each of its ways' (asked apart: their tags), credited)
        licensed = source("ohm-ways-licensed.json", query=ohm_ways_licensed_query(asked.get()))
        known = cache.value("ohm licences", ohm_licences())
        check_ohm_credited(cache.step(ohm_credits, licensed, known, *ohm.values()).get())
        fills = cache.value("fills", past_fills())
        pieces = cache.step(_fill_pieces, held_countries, held_admin1, fills)
        ids = cache.step(_state_items, ever, fills, *ohm.values())
        titles = cache.step(_state_articles)
        named = cache.value("named", wikidata_items(folder, refresh_history, ids.get(), titles.get()))

        # (each year three steps, `past_states`' stages: a change to the writing, the end most often
        # changed, makes only it again)
        def stages(year: int) -> tuple[Step, ...]:
            found = cache.step(_past_found, ohm[year], named, nations, year=year, name=f"found {year}")
            year_fills = cache.value(f"fills {year}", fills.get().get(str(year), []))
            whole = cache.step(
                _past_filled, found, named, nations, pieces, year_fills, year=year, name=f"filled {year}"
            )
            return found, whole, cache.step(_past_written, whole, nations, year=year, name=f"states {year}")

        return {year: stages(year) for year in LAYERS}

    # (today's package alone, `present_only`: the past's states and the history package not
    # made, the build's longest steps; a release builds both)
    layers = {} if present_only else past_layers()
    # (the past's years, each read by none of the others and the build's longest steps, three
    # quarters of a cold build: made side by side, some gigabyte each, the oldest (longest) first,
    # a year's next stage as soon as the one before is made)
    cache.make_all([step for steps in layers.values() for step in steps], workers=min(4, os.process_cpu_count() or 1))
    states = {year: steps[-1] for year, steps in layers.items()}
    # (the rivers' names in the page's languages they lack: Wikidata's, kept in RIVERS_FILE)
    found_rivers = cache.step(
        rivers, main_rivers, cache.step(regional_rivers, europe, north_america, australia, main_rivers), lakes
    )
    named_rivers = cache.step(
        _named_rivers, found_rivers, cache.value("river names", river_labels(found_rivers.get(), refresh_history))
    )
    made = {
        "atlas.cbor": whole,
        "rivers.cbor": named_rivers,
        "reliefs.cbor": all_reliefs,
        "waters.cbor": all_waters,
        "ways.cbor": cache.step(seaways, whole, all_waters, all_reliefs, capes, *states.values()),
    }
    # (the past states' nodes off their coasts: the history package's, each in its layer)
    past_ways = made["ways.cbor"].get().pop("past", {})
    world_data = whole.get()
    names = cache.step(_names, all_regions, whole, *states.values()).get()
    present = shipped(PRESENT)
    # (every outline stored by delta: encoded; ways.cbor's nodes are no line, names.cbor none)
    # (each country's name point, ways.cbor's, in atlas.cbor too: a map naming its countries reads
    # no ways.cbor, three times larger, unless it has routes or flows)
    points = {code: c["at"] for code, c in made["ways.cbor"].get()["countries"].items()}
    countries = {
        code: c | ({"at": points[code]} if code in points else {}) for code, c in world_data["countries"].items()
    }
    present |= {
        "atlas.cbor": _outlines({k: v for k, v in world_data.items() if k != "years"} | {"countries": countries})
    }
    present |= {
        name: _data({k: v for k, v in step.get().items() if k != "past"})
        if name == "ways.cbor"
        else _outlines(step.get())
        for name, step in made.items()
        if name != "atlas.cbor"
    }
    present |= {f"regions/{code}.cbor": _data(arced_regions(data)) for code, data in sorted(all_regions.get().items())}
    # Each country's outline for a wide frame (a world map drawn as fast as a country's)
    present["coarse.cbor"] = _outlines(coarsen(world_data["countries"]), outlines=True)
    present["names.cbor"] = _data({"regions": names["regions"]})
    past = shipped(PAST)
    past["history.cbor"] = _data({"years": world_data["years"], "states": names["states"]})
    # (each layer's rings in its period's table, a ring the same from one year to the next once)
    fine = {year: encoded(with_ways(step.get(), past_ways.get(str(year), {}))) for year, step in states.items()}
    coarse = {year: encoded(coarsen(step.get()["countries"]), outlines=True) for year, step in states.items()}
    past |= {name: _data(data) for name, data in (shared_rings(fine) | shared_rings(coarse, "-coarse")).items()}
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
