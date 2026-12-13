"""The sources (tools/atlas.py): downloaded (Natural Earth's, CLDR's, Wikidata's and Wikipedia's
answers), asked again when a server cannot answer now, kept (Sources: a folder, the machine's
sources folder, the release `sources`); the places of history and the sea's passages, what
Wikidata gave for them kept in tools/atlas-history.json and tools/atlas-passages.json."""

import hashlib
import http.client
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from atlas_archives import ROOT
from atlas_names import CLDR_LANGUAGES, wikidata_languages
from atlas_sources import Release

SOURCE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/"
# Countries' usual names (Unicode CLDR: "Chine", "Stati Uniti", "Vietnã"; Natural Earth's are
# sometimes the official ones, "République populaire de Chine"), Brazil's Portuguese as CLDR's pt
CLDR = "https://cdn.jsdelivr.net/npm/cldr-localenames-full@46.0.0/main/{}/territories.json"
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
    # Prehistory and Antiquity's sites that are no towns
    (
        "Lascaux",
        ("grotte de Lascaux", "Höhle von Lascaux", "cueva de Lascaux", "grotta di Lascaux", "gruta de Lascaux"),
    ),
    (
        "Chauvet Cave",
        ("grotte Chauvet", "Chauvet", "Chauvet-Höhle", "cueva de Chauvet", "grotta Chauvet", "gruta Chauvet"),
    ),
    ("Carnac stones", ("Carnac", "alignements de Carnac", "Steinreihen von Carnac", "alineamientos de Carnac")),
    *[(t, ()) for t in ("Tautavel", "Stonehenge", "Knossos", "Mycenae", "Machu Picchu", "Petra", "Angkor Wat")],
    # The Middle Ages' and modern times' sites
    ("Mont-Saint-Michel", ("Mont Saint-Michel", "le Mont-Saint-Michel")),
    ("Nafpaktos", ("Lépante", "Lepanto", "Naupactus")),
    ("Gorée", ("île de Gorée", "Goree", "Insel Gorée", "isla de Gorea", "isola di Gorée", "ilha de Gorée")),
    # The 20th century's sites
    ("Pearl Harbor", ()),
    ("Omaha Beach", ()),
    ("Arromanches-les-Bains", ("Arromanches",)),
    ("Évian-les-Bains", ("Évian", "Evian")),
    ("Chernobyl", ("Tchernobyl", "Tschernobyl", "Chernóbil", "Černobyl'", "Chernobil")),
    # The places of geography lessons that are no towns, or that a lesson names as no town does:
    # airports, ports, business districts, technopoles, a spaceport
    (
        "Paris Charles de Gaulle Airport",
        ("Roissy", "Roissy-Charles-de-Gaulle", "aéroport de Roissy", "aéroport Charles-de-Gaulle"),
    ),
    ("Fos-sur-Mer", ("Fos",)),
    ("La Défense", ("quartier de La Défense",)),
    ("Sophia Antipolis", ()),
    ("Rungis International Market", ("Rungis", "marché de Rungis", "MIN de Rungis")),
    ("Guiana Space Centre", ("Kourou", "centre spatial guyanais", "CSG", "base spatiale de Kourou")),
    ("Silicon Valley", ()),
    ("Disneyland Paris", ("Marne-la-Vallée",)),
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


def wikidata_places(
    listed: list, prefix: str, folder: Path | None = None, missing_ok: bool = False, items: bool = False
) -> list:
    """A list's places from Wikidata: (names, (longitude, latitude)) each, the names it gives
    in the page's languages then the list's own; its item too ("q") with `items`."""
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
            | ({"q": entity["id"]} if items else {})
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


WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"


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
