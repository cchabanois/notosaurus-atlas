"""Today's rivers, lakes, reliefs and waters (tools/atlas.py: rivers.cbor, reliefs.cbor,
waters.cbor, atlas.cbor's lakes): Natural Earth's, named in the page's languages (RIVER_NAMES',
Wikidata's), the reservoirs dated."""

import heapq
import json
import math
import re
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict

import shapely
from atlas_archives import ROOT
from atlas_download import WIKIDATA_SPARQL, asked, download, wikidata_places, written
from atlas_names import CLDR_LANGUAGES, fold, in_languages, named, names, tagged
from atlas_seaways import CANALS
from atlas_shapes import (
    FINE_TOLERANCE,
    SCALE,
    TOLERANCE,
    area_of,
    box,
    fine_tolerance,
    ints,
    land_of,
    one_side,
    parts,
    tolerance,
)
from shapely.geometry import shape

REGIONAL_LEAST = 200  # km
REGIONAL_SAME = 2  # degrees: a regional river this near the world's of its name is that one
REGIONAL_KINDS = ("River", "River (Intermittent)", "Lake Centerline")
LAKE_LEAST = 100  # km²: a 1:10m lake this large or more drawn too (smaller: its river's line goes on)
LAKE_SAME = 0.5  # a 1:10m lake this much within the 1:50m ones is one of them
RESERVOIRS_FILE = ROOT / "tools" / "atlas-reservoirs.json"  # what Wikidata gave for the reservoirs, kept
# A reservoir Wikidata calls a lake and nothing made (a natural lake a dam raised: Imandra,
# Manapouri, Pukaki): never dated, drawn on every map. Natural: lake, group of lakes; made:
# reservoir, artificial lake, dam, hydroelectric power station
NATURAL_LAKES = {"Q23397", "Q5398426"}
MADE_LAKES = {"Q131681", "Q3253281", "Q12323", "Q15911738"}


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
    # (the basin a lesson names by its forest's region: Natural Earth's "AMAZON BASIN")
    (("AMAZON BASIN",), ("Amazonie", "Amazonia", "Amazonien", "Amazonia", "Amazzonia", "Amazônia", "Amazonas")),
    (
        ("GREAT RIFT VALLEY",),
        ("Grand Rift", "Great Rift Valley", "Ostafrikanischer Graben", "Gran Valle del Rift",
         "Grande Rift Valley", "Grande Vale do Rift", "Rift Valley", "vallée du Grand Rift", "rift est-africain",
         "East African Rift",
         "Großer Afrikanischer Grabenbruch", "Ostafrikanisches Grabensystem", "Rift africain"),
    ),
]  # fmt: skip
# What a relief is drawn as: Natural Earth's classes
RELIEF_KINDS = {
    "Range/mtn": "mountain", "Foothills": "mountain", "Gorge": "mountain",
    "Plateau": "plateau", "Desert": "desert",
    "Plain": "plain", "Lowland": "plain", "Basin": "plain", "Valley": "plain", "Delta": "plain",
    "Wetlands": "plain", "Tundra": "plain",
    "Pen/cape": "land", "Peninsula": "land", "Isthmus": "land", "Island": "land",
    "Island group": "land", "Coast": "land", "Geoarea": "land", "Continent": "land",
}  # fmt: skip


# The reliefs at a point, which Natural Earth gives no outline: its peaks (1:10m elevation
# points, its "mountain" ones: Mont Blanc, Everest, Kilimanjaro), the peaks PEAKS lists, the
# landforms LANDFORMS lists; a point each ("r" empty), drawn as a mark (a peak's ▲) or a name
# alone (a landform's), never an outline guessed
POINTS_FILE = ROOT / "tools" / "atlas-reliefs.json"  # what Wikidata gave for the peaks and PEAKS, LANDFORMS, kept
# A peak Wikidata calls a volcano or a volcanic landform (a caldera: Krakatoa), or a subclass of
# either (stratovolcano): drawn as a volcano
VOLCANIC = ("Q8072", "Q29025902")
POINT_SAME = 0.1  # degrees: a peak PEAKS lists this near one of Natural Earth's that has no Wikidata item is that one
# The peaks a lesson names that Natural Earth lacks (Stromboli, Mount St. Helens) or holds without
# its Wikidata item (Vesuvius, Etna: never told a volcano): from Wikidata (CC0), each by its
# English Wikipedia article, its names in the page's languages and its point, plus names
# Wikidata lacks
PEAKS = [
    *[(t, ()) for t in ("Mount Vesuvius", "Mount Etna", "Mount Stromboli", "Mount St. Helens")],
    ("Piton de la Fournaise", ()),
    *[(t, ()) for t in ("Popocatépetl", "Mauna Loa", "Kīlauea", "Hekla", "Eyjafjallajökull", "Mount Nyiragongo")],
    *[(t, ()) for t in ("Cotopaxi", "Taal Volcano", "Mont Ventoux", "Puy de Dôme", "Mont Aigoual", "Vignemale")],
    *[(t, ()) for t in ("Mont Gerbier de Jonc", "Pic du Midi de Bigorre", "Grand Ballon", "Jungfrau", "Mount Sinai")],
    ("Annapurna", ("Annapurna",)),
    ("Kangchenjunga", ("Kangchenjunga", "Kanchenjunga")),
]
# The landforms a lesson names that Natural Earth has no outline for (France's basins and
# massifs, the Po's plain): their names and points from Wikidata (CC0), as PEAKS', named there
LANDFORMS = [
    ("Armorican Massif", ()),
    ("Paris Basin", ()),
    ("Aquitaine Basin", ("Bassin aquitain",)),
    ("Po Valley", ("plaine du Pô", "Pianura Padana", "Plaine padane")),
    ("Camargue", ()),
    ("Cotentin Peninsula", ("presqu'île du Cotentin", "péninsule du Cotentin", "Cotentin")),
    ("Sologne", ()),
    ("Landes de Gascogne", ("Landes", "forêt des Landes", "landes de Gascogne")),
    ("Morvan", ()),
    ("Limagne", ()),
    ("Chaîne des Puys", ("Monts Dômes",)),
    ("Causses", ("Grands Causses", "Causses")),
    ("Brie (region)", ()),
    ("Upper Rhine Plain", ("plaine d'Alsace", "plaine du Rhin", "fossé rhénan")),
    ("Black Forest", ()),
    ("Meseta Central", ("Meseta", "Meseta ibérique")),
    ("Scottish Highlands", ("Highlands",)),
]
# A peak's word for a mountain or a volcano ahead of its own name (Natural Earth's "Monte Etna",
# "Gunung Tambora", Wikidata's "mont Blanc"): its name without it a key too ("Etna", "Tambora"),
# unless what is left starts with a link (« puy de Dôme »); a name with none, with the page's
# languages' word ahead (PEAK_AHEAD) too (« mont Everest », "Mount Etna")
_PEAK_WORDS = ("mont", "mount", "mt", "monte", "pic", "pico", "puy", "volcan", "volcano", "vulkan", "vulcano", "vulcao")
_PEAK_WORDS += ("gunung", "gora", "jebel", "jabal", "djebel", "cerro", "nevado", "volcan de")
PEAK_AHEAD = ("mont", "mount", "monte")


def peak_keys(all_names: list[str]) -> set[str]:
    """A peak's names as a lesson writes them: with its word for mountain or without
    (_PEAK_WORDS, PEAK_AHEAD)."""
    keys = set()
    for name in all_names:
        key = fold(name)
        bare = {key}
        for word in _PEAK_WORDS:
            rest = key.removeprefix(word + " ")
            if rest != key and rest and rest.split()[0] not in _LINKS:
                bare.add(rest)
        if key and key.split()[0] not in _PEAK_WORDS:
            bare |= {f"{ahead} {key}" for ahead in PEAK_AHEAD}
        keys |= bare
    return keys


def point_items(peaks: dict) -> list[str]:
    """The Wikidata items of Natural Earth's peaks."""
    return sorted({f["properties"]["wikidataid"] for f in peak_features(peaks) if f["properties"].get("wikidataid")})


def peak_features(peaks: dict) -> list:
    """Natural Earth's peaks: its elevation points of the class "mountain", named."""
    return [
        f for f in peaks["features"] if f["properties"].get("featurecla") == "mountain" and f["properties"].get("name")
    ]


def _unqualified(label: str) -> str:
    """A label without what Wikidata tells it apart by ("Brie (região)": "Brie")."""
    return re.sub(r"\s*\([^)]*\)$", "", label).strip()


def relief_points(items: list[str], refresh: bool = False) -> dict:
    """What the reliefs at a point take from Wikidata (CC0), as POINTS_FILE keeps them: each
    peak's (Natural Earth's `items`, PEAKS') names in the page's languages and whether it is a
    volcano (VOLCANIC: "v"), by its item ("items"); PEAKS' and LANDFORMS' places, each its
    article's title, its item, names and point ("places"). What it lacks asked (all with
    `refresh`), then kept."""
    kept = {} if refresh or not POINTS_FILE.is_file() else json.loads(POINTS_FILE.read_text(encoding="utf-8"))
    listed = PEAKS + LANDFORMS
    before = {p["title"]: p for p in kept.get("places", [])}
    new = [(t, more) for t, more in listed if t not in before]
    asked_places = wikidata_places(new, "wikidata-reliefs", None, items=True) if new else []
    for (t, _), found in zip(new, asked_places, strict=True):
        names_found = list(dict.fromkeys(_unqualified(n) for n in found["n"]))
        labels = {lang: _unqualified(label) for lang, label in found["l"].items()}
        before[t] = {"title": t, "q": found["q"], "n": names_found, "l": labels, "xy": list(found["xy"])}
    places = [before[t] for t, _ in listed]
    wanted = sorted({*items, *(before[t]["q"] for t, _ in PEAKS)})
    facts = kept.get("items", {})
    asked = [i for i in wanted if i not in facts]
    for start in range(0, len(asked), 200):
        batch = " ".join(f"wd:{i}" for i in asked[start : start + 200])
        found: dict = {i: {"v": False, "l": {}} for i in asked[start : start + 200]}
        query = (
            f"SELECT DISTINCT ?i WHERE {{ VALUES ?i {{{batch}}} VALUES ?v {{"
            + " ".join(f"wd:{v}" for v in VOLCANIC)
            + "} ?i wdt:P31/wdt:P279* ?v }"
        )
        url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
        for b in download(f"wikidata-volcanoes-{start}.json", None, url)["results"]["bindings"]:
            found[b["i"]["value"].rsplit("/", 1)[1]]["v"] = True
        query = (
            f"SELECT ?i ?l WHERE {{ VALUES ?i {{{batch}}} ?i rdfs:label ?l. "
            + 'FILTER(LANG(?l) IN ("fr","en","de","es","it","pt","pt-br")) }'
        )
        url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
        said: dict = defaultdict(dict)
        for b in download(f"wikidata-peaks-{start}.json", None, url)["results"]["bindings"]:
            said[b["i"]["value"].rsplit("/", 1)[1]][b["l"]["xml:lang"]] = _unqualified(b["l"]["value"])
        for i, labels in said.items():
            # (Brazil's Portuguese when Portugal's is missing)
            labels.setdefault("pt", labels.get("pt-br"))
            found[i]["l"] = {lang: labels[lang] for lang in CLDR_LANGUAGES if labels.get(lang)}
        facts |= found
    out = {"items": {i: facts[i] for i in wanted}, "places": places}
    line = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    lines = [json.dumps(i) + ":" + line(f) for i, f in out["items"].items()]
    rows = [line(p) for p in places]
    text = '{"items":{\n' + ",\n".join(lines) + '\n},\n"places":[\n' + ",\n".join(rows) + "\n]}\n"
    written(POINTS_FILE, text.encode())
    return out


def at_point(x: float, y: float) -> dict:
    """A relief's place at a point, in the atlas's units: its box, no rings, its name's place."""
    at = [round(x * SCALE), round(y * SCALE)]
    return {"b": [*at, *at], "r": [], "at": [at]}


def peak_reliefs(peaks: dict, points: dict) -> list:
    """The peaks: Natural Earth's (its names, Wikidata's for its item), each PEAKS lists given
    its item and names (the same item, or one with none within POINT_SAME), then PEAKS' others;
    a volcano's kind "volcano" (Wikidata's "v"), another's "peak"."""
    facts = points["items"]
    listed = {p["title"]: p for p in points["places"]}
    extra = [listed[t] | {"more": list(more)} for t, more in PEAKS]
    out = []
    for feature in peak_features(peaks):
        p = feature["properties"]
        x, y = feature["geometry"]["coordinates"]
        item = p.get("wikidataid")
        same = [
            e
            for e in extra
            if e["q"] == item or (not item and abs(e["xy"][0] - x) <= POINT_SAME and abs(e["xy"][1] - y) <= POINT_SAME)
        ]
        for e in same:
            extra.remove(e)
        item = item or (same[0]["q"] if same else None)
        theirs = facts.get(item or "", {})
        own = names(p, p["name"], *(p.get("name_alt") or "").split("|"))
        more = [n for e in same for n in [*e["n"], *e["more"]]]
        all_names = list(dict.fromkeys([*own, *theirs.get("l", {}).values(), *more]))
        # (its height ("e", metres): a name two peaks share, the higher found, where a map shows neither)
        height = {"e": round(p["elevation"])} if isinstance(p.get("elevation"), int | float) else {}
        peak = named(all_names, at_point(x, y) | {"c": "volcano" if theirs.get("v") else "peak"} | height)
        peak["k"] = sorted(set(peak["k"]) | peak_keys(peak["n"]))
        out.append(tagged(peak, theirs.get("l", {}), *(e["l"] for e in same), in_languages(p)))
    for e in extra:
        theirs = facts.get(e["q"], {})
        kind = {"c": "volcano" if theirs.get("v") else "peak"}
        peak = named(list(dict.fromkeys([*e["n"], *e["more"]])), at_point(*e["xy"]) | kind)
        peak["k"] = sorted(set(peak["k"]) | peak_keys(peak["n"]))
        out.append(tagged(peak, e["l"]))
    return out


def landform_reliefs(points: dict) -> list:
    """LANDFORMS' reliefs: named at their point (kind "landform"), no outline."""
    listed = {p["title"]: p for p in points["places"]}
    out = []
    for t, more in LANDFORMS:
        place = listed[t]
        landform = named(list(dict.fromkeys([*place["n"], *more])), at_point(*place["xy"]) | {"c": "landform"})
        out.append(tagged(landform, place["l"]))
    return out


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


def _words(name: str) -> list[str]:
    """A name's words, folded (fold's), their letters alone: "Rhône" ["rhone"], "Shelon`" ["shelon"]."""
    return [w for w in (re.sub(r"[^a-z]", "", word) for word in fold(name).split()) if w]


def _fuller(feature: dict, other: dict) -> bool:
    """Whether the river feature `other`'s name is fuller than `feature`'s: as many words, each
    with all the letters of `feature`'s, in their order, and more ("Rhône" than "Rhne", "Faxälven"
    than "Faxa"), or the same letters spelt otherwise on a River than on a Lake Centerline
    ("Shelon`" than "Shelon"). A word more is another river (the Crow's "North Fork Crow")."""
    p, q = feature["properties"], other["properties"]
    mine, theirs = _words(p["name"]), _words(q["name"])
    if q["name"].strip() == p["name"].strip() or not mine or len(mine) != len(theirs):
        return False

    def within(short: str, long: str) -> bool:
        rest = iter(long)
        return all(c in rest for c in short)

    if not all(within(a, b) for a, b in zip(mine, theirs, strict=True)):
        return False
    return mine != theirs or (q["featurecla"], p["featurecla"]) == ("River", "Lake Centerline")


def mended_names(features: list) -> list:
    """Natural Earth's river features whose name lost letters ("Rhne", the Rhône's Lake
    Centerline through Lake Geneva; "Kokemaen", the River of the Kokemäenjoki's centerlines):
    each named as the feature of its river (its rivernum) it touches whose name is fuller
    (_fuller's), the fullest. A name with letters none other has kept (the Snake's centerline,
    its River "Columbia")."""
    by_river: dict = defaultdict(list)
    for i, f in enumerate(features):
        p = f["properties"]
        kind, number = p.get("featurecla"), p.get("rivernum")
        if (
            (p.get("name") or "").strip()
            and f["geometry"]
            and kind in ("River", "Lake Centerline")
            and number is not None
        ):
            by_river[number].append(i)
    out = list(features)
    for found in by_river.values():
        for i in found:
            p = features[i]["properties"]
            line = shape(features[i]["geometry"])
            better = [
                features[j]
                for j in found
                if _fuller(features[i], features[j]) and shape(features[j]["geometry"]).distance(line) <= TOLERANCE
            ]
            if better:
                q = max(better, key=lambda f: len("".join(_words(f["properties"]["name"]))))["properties"]
                kept = {k: v for k, v in p.items() if not k.lower().startswith("name")}
                out[i] = features[i] | {
                    "properties": kept | {k: v for k, v in q.items() if k.lower().startswith("name")}
                }
    return out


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
    for feature in mended_names(river_parts(main_rivers["features"])) + mended_names(europe["features"]):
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
            # (none, or shorter than the least a drawing keeps: no map shows it, never a river
            # of its own; a piece of a centerline a drawn lake left, Lake Ladoga's "Msta")
            if not lines or line.length < TOLERANCE:
                continue
            # (its course for a regional map, finer: fine/rivers.cbor's, atlas.py takes it out)
            fine_line = whole.simplify(fine_tolerance(whole) / 2)
            fine_lines = [ints(p) for p in one_side([list(g.coords) for g in parts(fine_line) if len(g.coords) >= 2])]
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
                | ({"i": 1} if all(item[4] for item in cluster) else {})
                | ({"_fine": {"l": fine_lines}} if sum(map(len, fine_lines)) > sum(map(len, lines)) else {}),
            )
            curated = RIVER_LANGUAGES.get(RIVER_NAMES[key][0][0], ()) if isinstance(key, int) else ()
            out.append(
                tagged(
                    river, dict(zip(CLDR_LANGUAGES, curated, strict=False)), *(langs for _, _, langs, _, _ in cluster)
                )
            )
    return out


# A river's end Natural Earth puts at its sea (its 1:10m coast this near, degrees) that a map
# draws this far inland or more: prolonged to the water the map draws (rivers_to_sea)
SEA_NEAR = 0.01
SEA_GAP = 0.03
SEA_REACH = 4  # degrees: the water a river is prolonged through sought this far around its end
MEDIAL_STEP = 0.003  # degrees: a water's shore cut at this step for its medial axis


def rivers_to_sea(found: list, countries_10m: dict, countries: dict, fine_lands: dict, lakes: list) -> list:
    """The rivers, each end Natural Earth puts at its sea that a map draws inland prolonged to
    the water it draws. Natural Earth's 1:10m coast runs up a river's tidal reach (the Garonne to
    Bordeaux, the St. Lawrence to Cornwall, the Elbe to Hamburg), the river's line ending there;
    the coast a map draws, simplified, closes that reach (at the Bec d'Ambès, at Quebec, at
    Cuxhaven), the river ending inland. Its line is drawn on, at each scale (its own, "l": a
    country's map; its fine one, "_fine": a regional map), along the medial axis of the 1:10m
    water that map draws as land (medial_way), to the water it draws (a sea, a lake): Natural
    Earth's own water, its middle, nothing placed by eye. The way meeting another one first (in
    a water several rivers end in, the longest way from it to the sea first: the St. Lawrence's
    from Cornwall) stops there: a tributary joins it (the Ottawa, the Richelieu). An end at
    another river's line already, or at no water Natural Earth has, as it was."""
    land10 = shapely.union_all([shape(f["geometry"]) for f in countries_10m["features"] if f["geometry"]])
    shapely.prepare(land10)
    coast10 = shapely.STRtree(list(shapely.get_parts(shapely.segmentize(land10.boundary, 0.5))))
    normal = [c["r"] for c in countries.values() if c.get("r")]
    fine = [fine_lands.get(code) or c["r"] for code, c in countries.items() if c.get("r") or fine_lands.get(code)]
    drawn = {
        "l": (land_of([r for rings in normal for r in rings]), [lake["r"] for lake in lakes]),
        "_fine": (
            land_of([r for rings in fine for r in rings]),
            [lake.get("_fine", {}).get("r") or lake["r"] for lake in lakes],
        ),
    }
    out = [{**river} for river in found]
    for key, (land, lake_rings_) in drawn.items():
        land = land.difference(land_of([r for rings in lake_rings_ for r in rings]))
        shapely.prepare(land)
        coast = shapely.STRtree(list(shapely.get_parts(shapely.segmentize(land.boundary, 0.5))))
        detail = (FINE_TOLERANCE if key == "_fine" else TOLERANCE) / 2
        lines = {i: [list(map(tuple, line)) for line in lines_of(river, key)] for i, river in enumerate(out)}
        owners, shapes = [], []
        for i, ls in lines.items():
            for line in ls:
                if len(line) >= 2:
                    owners.append(i)
                    shapes.append(shapely.LineString([(x / SCALE, y / SCALE) for x, y in line]))
        others = shapely.STRtree(shapes)
        ways = []
        for i, ls in lines.items():
            for j, line in enumerate(ls):
                for last in (False, True):
                    x, y = line[-1] if last else line[0]
                    end = shapely.Point(x / SCALE, y / SCALE)
                    if nearest(coast10, end) > SEA_NEAR or not land.contains(end) or nearest(coast, end) < SEA_GAP:
                        continue
                    # (at another river's line already: it meets it)
                    near = others.query(end.buffer(SEA_NEAR))
                    if any(owners[k] != i and shapes[k].distance(end) < SEA_NEAR for k in near):
                        continue
                    around = end.buffer(SEA_REACH)
                    water = around.difference(land10).intersection(land)
                    met = [g for g in parts(water) if g.geom_type == "Polygon" and g.distance(end) < SEA_NEAR]
                    if not met:
                        continue
                    drawn_water = around.difference(land).buffer(SEA_NEAR / 2)
                    shapely.prepare(drawn_water)
                    way = medial_way(max(met, key=lambda g: g.area), (end.x, end.y), drawn_water)
                    if way:
                        ways.append((i, j, last, way))
        # (the longest way first; one meeting a way kept stops there)
        ways.sort(key=lambda w: -shapely.LineString(w[3]).length)
        kept: list = []
        for i, j, last, way in ways:
            if kept:
                met_way = shapely.union_all([k.buffer(SEA_NEAR / 2) for k in kept])
                shapely.prepare(met_way)
                at = next((n for n, q in enumerate(way[1:], 1) if met_way.contains(shapely.Point(q))), None)
                way = way[: at + 1] if at is not None else way
            kept.append(shapely.LineString(way))
            simple = shapely.LineString(way).simplify(detail)
            added = [(round(x * SCALE), round(y * SCALE)) for x, y in simple.coords][1:]
            line = lines[i][j]
            added = [q for n, q in enumerate(added) if q != (added[n - 1] if n else (line[-1] if last else line[0]))]
            lines[i][j] = line + added if last else added[::-1] + line
        for i, ls in lines.items():
            if ls == [list(map(tuple, line)) for line in lines_of(out[i], key)]:
                continue
            new = [[list(q) for q in line] for line in ls]
            if key == "l":
                out[i] = {**out[i], "l": new, "b": box(new)}
            else:
                out[i] = {**out[i], "_fine": {**out[i].get("_fine", {}), "l": new}}
    # (fine lines kept only when finer than its own, as rivers' are: its own drawn on may have
    # caught up with them)
    for i, river in enumerate(out):
        if "_fine" in river and sum(map(len, river["_fine"]["l"])) <= sum(map(len, river["l"])):
            out[i] = {k: v for k, v in river.items() if k != "_fine"}
    return out


def lines_of(river: dict, key: str) -> list:
    """A river's lines at a scale: its own ("l"), or its fine ones ("_fine": a regional map's;
    a river without, its own, which a regional map draws then)."""
    return river["l"] if key == "l" else river.get("_fine", {}).get("l") or river["l"]


def nearest(tree, point) -> float:
    """How far a point lies from the nearest of a tree's geometries."""
    return tree.geometries[tree.query_nearest(point)[0]].distance(point)


def medial_way(water, start: tuple, stop) -> list | None:
    """The way from `start` through `water` along its medial axis (the edges of the Voronoi
    diagram of its shore, cut at MEDIAL_STEP, that lie within it) to the first point within
    `stop` (prepared): its points from `start`, or None when none reaches it."""
    shore = [q for ring in parts(water.boundary) for q in shapely.segmentize(ring, MEDIAL_STEP).coords]
    edges = shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint(shore), only_edges=True))
    segments = [shapely.LineString(pair) for e in edges for pair in zip(e.coords, e.coords[1:], strict=False)]
    inside = shapely.contains(water.buffer(1e-9), segments)
    graph: dict = defaultdict(list)
    for segment, kept in zip(segments, inside, strict=True):
        if kept:
            a, b = segment.coords
            graph[a].append((b, math.dist(a, b)))
            graph[b].append((a, math.dist(a, b)))
    if not graph:
        return None
    first = min(graph, key=lambda n: math.dist(n, start))
    far, before, queue = {first: 0.0}, {}, [(0.0, first)]
    while queue:
        d, n = heapq.heappop(queue)
        if d > far[n]:
            continue
        if d > 0 and stop.contains(shapely.Point(n)):
            way = [n]
            while way[-1] in before:
                way.append(before[way[-1]])
            return [start, *way[::-1]]
        for m, step in graph[n]:
            if d + step < far.get(m, math.inf):
                far[m], before[m] = d + step, n
                heapq.heappush(queue, (d + step, m))
    return None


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


def fine_of(geometry, drawn: dict) -> dict:
    """An area's rings for a regional map ("_fine": fine/<kind>.cbor's, atlas.py takes them out of
    its place), when they keep more points than `drawn`'s; else none."""
    fine = area_of(geometry, fine=True).get("r", [])
    return {"_fine": {"r": fine}} if sum(map(len, fine)) > sum(map(len, drawn.get("r", []))) else {}


def reliefs(regions: dict, peaks: dict | None = None, points: dict | None = None) -> list:
    """The reliefs: Natural Earth's outlined ones (its geographic regions, RELIEF_KINDS', named
    in the page's languages, RELIEF_NAMES' too), then those at a point (peak_reliefs,
    landform_reliefs; `points`, relief_points')."""
    added = {fold(part): more for found, more in RELIEF_NAMES for part in found}
    out = []
    for feature in regions["features"]:
        p = feature["properties"]
        kind = RELIEF_KINDS.get(p.get("FEATURECLA"))
        drawn = area_of(shape(feature["geometry"])) if kind and feature["geometry"] else {}
        if drawn:
            drawn |= fine_of(shape(feature["geometry"]), drawn)
            more = added.get(fold(p["NAME"]), ())
            all_names = list(dict.fromkeys([*more, *names(p, p["NAME"], p.get("NAMEALT") or "")]))
            curated = dict(zip(CLDR_LANGUAGES, more, strict=False)) if len(more) >= len(CLDR_LANGUAGES) else {}
            out.append(tagged(named(all_names, drawn | {"c": kind}), curated, in_languages(p)))
    if peaks is not None and points is not None:
        out += peak_reliefs(peaks, points) + landform_reliefs(points)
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
    # (the Aral Sea, two lakes since it shrank: a lesson names them as one, either's name both's)
    "South Aral Sea": ("mer d'Aral", "Aral Sea", "Aralsee", "mar de Aral", "lago d'Aral", "Aral"),
    "North Aral Sea": ("mer d'Aral", "Aral Sea", "Aralsee", "mar de Aral", "lago d'Aral", "Aral"),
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
            drawn |= fine_of(shape(feature["geometry"]), drawn)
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
    drawn = [(lake | fine_of(shape(f["geometry"]), lake) if lake else lake, f) for lake, f in drawn]
    return [
        lake | ({"y": f["properties"]["_year"]} if f["properties"].get("_year") else {}) for lake, f in drawn if lake
    ]
