"""The manual's GeoJSON files of one's own (docs/*.geojson): open data fetched, simplified to a
school map's few hundred points, written with their source (a "source" member, GeoJSON's
foreign members). Run again to refresh them; the manual draws them, the tests compile it.

- docs/national-parks.geojson: metropolitan France's eight national parks, each its heart on
  land and its area of adhesion joined, as Parcs nationaux de France publishes their outlines;
  property "name", without "Parc national de". Licence Ouverte 2.0.
- docs/brittany-intercommunalities.geojson: Brittany's intercommunalities (EPCI: those of its region, 53,
  one crossing into another region whole), Etalab's 2024 outlines (IGN's ADMIN EXPRESS), their
  density in inhabitants per km² (property "density"), their municipal population (INSEE) over
  their area, as geo.api.gouv.fr serves them the day it is run (the file's "source"). Areas the
  atlas lacks: its regions are countries' first-level divisions and their groups, never these.
  Licence Ouverte 2.0.
- docs/oppida.geojson: the oppida (Q192601) Wikidata places in France, each its point
  (P625) and French name (property "name"). CC0.

Needs shapely (requirements.txt).
"""

import datetime
import json
import re
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union

DOCS = Path(__file__).resolve().parent.parent / "docs"
AGENT = {"User-Agent": "notosaurus-atlas-docs (https://github.com/cchabanois/notosaurus-atlas)"}
PARCS = (
    "https://static.data.gouv.fr/resources/contours-des-11-parcs-nationaux-de-france/20260211-094019/"
    "pnx-coeur-aa-ama.geojson"
)
# (the overseas parks: Guiana's, Guadeloupe's, Réunion's, on maps of their own)
OVERSEAS = ("Parc amazonien de Guyane", "Parc national de la Guadeloupe", "Parc national de La Réunion")
# (a park's name as its decree writes it, where the file leaves its capital's accent out)
ACCENTED = {"Ecrins": "Écrins"}
EPCI_2024 = "https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2024/geojson/epci-1000m.geojson"
EPCI_POPULATION = "https://geo.api.gouv.fr/epcis?fields=nom,code,population,surface,codesRegions&format=json"
BRETAGNE = "53"
WIKIDATA = "https://query.wikidata.org/sparql"
OPPIDA = """SELECT ?place ?name ?point WHERE {
  ?place wdt:P31 wd:Q192601; wdt:P17 wd:Q142; wdt:P625 ?point.
  ?place rdfs:label ?name. FILTER(LANG(?name) = "fr")
}"""
# (a school map's few hundred points: a hundredth of a degree, a kilometre or so)
TOLERANCE = 0.01


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=300) as answer:
        return answer.read()


def rounded(geometry: dict) -> dict:
    """A geometry's coordinates to three decimals (a hundred metres): a lighter file."""

    def walk(c):
        return [round(c[0], 3), round(c[1], 3)] if isinstance(c[0], float | int) else [walk(x) for x in c]

    return {"type": geometry["type"], "coordinates": walk(geometry["coordinates"])}


def solid(geometry, least: float = 0.005):
    """A geometry's polygons alone (a union's stray lines and points left out), each without the
    holes, nor the islets, smaller than `least` square degrees (the slivers simplified outlines
    leave between communes)."""
    parts = [geometry] if isinstance(geometry, Polygon) else getattr(geometry, "geoms", [])
    found = [g for g in parts if isinstance(g, Polygon)]
    kept = [Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area >= least]) for p in found if p.area >= least]
    return kept[0] if len(kept) == 1 else MultiPolygon(kept)


def write(name: str, features: list[dict], source: str) -> None:
    collection = {"type": "FeatureCollection", "source": source, "features": features}
    path = DOCS / name
    path.write_text(json.dumps(collection, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{path.name}: {len(features)} features, {path.stat().st_size // 1000} kB")


def parcs(answer: bytes) -> None:
    parts: dict[str, list] = {}
    for f in json.loads(answer)["features"]:
        p = f["properties"]
        # (a park's heart on land, "CTPN", and its area of adhesion, "AAPN": the park on land, its
        # marine heart and adjacent maritime area left out)
        name = " ".join(p.get("gest_site", "").split())
        if p.get("code_r_enp") not in ("CTPN", "AAPN") or name in OVERSEAS:
            continue
        short = re.sub(r"^Parc national (de la |des |du |de |d')", "", name)
        short = short[:1].upper() + short[1:]
        parts.setdefault(ACCENTED.get(short, short), []).append(shape(f["geometry"]).buffer(0))
    features = [
        {
            "type": "Feature",
            "properties": {"name": name},
            "geometry": rounded(mapping(solid(unary_union(ps).simplify(TOLERANCE / 2, preserve_topology=True)))),
        }
        # (in the alphabet's order, an accented capital with its letter: Écrins after Cévennes)
        for name, ps in sorted(parts.items(), key=lambda p: unicodedata.normalize("NFD", p[0]))
    ]
    write(
        "national-parks.geojson",
        features,
        "Metropolitan France's national parks, each its heart on land and its area of adhesion: Parcs "
        "nationaux de France, « Contours des 11 Parcs nationaux de France », https://www.data.gouv.fr/"
        "datasets/contours-des-11-parcs-nationaux-de-france (pnx-coeur-aa-ama.geojson of 2026-02-11), "
        "simplified. Licence Ouverte 2.0.",
    )


def epcis(outlines: bytes, figures: bytes) -> None:
    found = {e["code"]: e for e in json.loads(figures) if BRETAGNE in e.get("codesRegions", ())}
    features = []
    for f in json.loads(outlines)["features"]:
        e = found.get(f["properties"]["code"])
        if e is None:
            continue
        # (a finer outline than a country's: these are a region's parts)
        geometry = solid(shape(f["geometry"]).simplify(TOLERANCE / 2, preserve_topology=True))
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "code": e["code"],
                    "name": e["nom"],
                    "density": round(e["population"] / (e["surface"] / 100)),
                },
                "geometry": rounded(mapping(geometry)),
            }
        )
    write(
        "brittany-intercommunalities.geojson",
        sorted(features, key=lambda f: f["properties"]["code"]),
        "Brittany's intercommunalities (EPCI). Outlines: Etalab, contours administratifs 2024 (IGN "
        "ADMIN EXPRESS), simplified to 1,000 m. Density: their municipal population (INSEE) over "
        f"their area, as geo.api.gouv.fr served them on {datetime.date.today().isoformat()}. Licence Ouverte 2.0.",
    )


def oppida(answer: bytes) -> None:
    features = []
    for b in sorted(json.loads(answer)["results"]["bindings"], key=lambda b: b["place"]["value"]):
        lon, lat = (float(v) for v in b["point"]["value"].removeprefix("Point(").removesuffix(")").split())
        features.append(
            {
                "type": "Feature",
                "properties": {"name": b["name"]["value"], "wikidata": b["place"]["value"].rsplit("/", 1)[1]},
                "geometry": {"type": "Point", "coordinates": [round(lon, 3), round(lat, 3)]},
            }
        )
    write(
        "oppida.geojson",
        features,
        f"Wikidata: oppida (Q192601) in France (P17 Q142), their coordinates (P625), on "
        f"{datetime.date.today().isoformat()}. CC0.",
    )


def main() -> None:
    query = WIKIDATA + "?" + urllib.parse.urlencode({"query": OPPIDA, "format": "json"})
    urls = (PARCS, EPCI_2024, EPCI_POPULATION, query)
    with ThreadPoolExecutor(len(urls)) as pool:
        parks, outlines, population, answer = pool.map(fetch, urls)
    parcs(parks)
    epcis(outlines, population)
    oppida(answer)


if __name__ == "__main__":
    main()
