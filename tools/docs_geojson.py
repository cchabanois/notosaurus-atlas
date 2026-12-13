"""The manual's GeoJSON files of one's own (docs/*.geojson): open data fetched, simplified to a
school map's few hundred points, written with their source (a "source" member, GeoJSON's
foreign members). Run again to refresh them; the manual draws them, the tests compile it.

- docs/massifs.geojson: France's six mountain massifs of the loi Montagne (decree of 16 January
  2004, amended 2016), each the communes ANCT classes in it (COG 2021, those partly in it whole) joined, their outlines
  Etalab's (IGN's ADMIN EXPRESS, communes 2021, simplified to 1,000 m); property "massif".
  Licence Ouverte 2.0.
- docs/departements.geojson: metropolitan France's departments (Etalab's 2024 outlines, from IGN's
  ADMIN EXPRESS), their density in inhabitants per km² (property "density"), each its communes'
  municipal population (INSEE) over their area, as geo.api.gouv.fr serves them the day it is
  run (property "source" of the file). Licence Ouverte 2.0.
- docs/oppida.geojson: the oppida (Q192601) Wikidata places in France, each its point
  (P625) and French name (property "name"). CC0.

Needs shapely (requirements.txt) and xlrd (ANCT's .xls; requirements-dev.txt).
"""

import datetime
import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import xlrd
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union

DOCS = Path(__file__).resolve().parent.parent / "docs"
AGENT = {"User-Agent": "notosaurus-atlas-docs (https://github.com/cchabanois/notosaurus-atlas)"}
MASSIFS_XLS = (
    "https://static.data.gouv.fr/resources/les-perimetres-de-massifs/20210907-123330/"
    "diffusion-zonages-massifs-cog2021.xls"
)
COMMUNES_2021 = "https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2021/geojson/communes-1000m.geojson"
DEPARTEMENTS_2024 = (
    "https://etalab-datasets.geo.data.gouv.fr/contours-administratifs/2024/geojson/departements-1000m.geojson"
)
COMMUNES_POPULATION = "https://geo.api.gouv.fr/communes?fields=population,surface,codeDepartement&format=json"
WIKIDATA = "https://query.wikidata.org/sparql"
OPPIDA = """SELECT ?place ?name ?point WHERE {
  ?place wdt:P31 wd:Q192601; wdt:P17 wd:Q142; wdt:P625 ?point.
  ?place rdfs:label ?name. FILTER(LANG(?name) = "fr")
}"""
# (the massifs of metropolitan France: the overseas ones are islands of their own)
MASSIFS = ("Alpes", "Corse", "Jura", "Massif Central", "Pyrénées", "Vosges")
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


def massifs(xls: bytes, communes: bytes) -> None:
    sheet = xlrd.open_workbook(file_contents=xls).sheet_by_name("Communes de massif (COG 2021)")
    header = next(r for r in range(sheet.nrows) if sheet.cell_value(r, 0) == "CODGEO")
    # (a commune partly in a massif, "Jura (partiellement)": whole in it, a school map's outline)
    massif_of = {
        sheet.cell_value(r, 0): sheet.cell_value(r, 2).removesuffix(" (partiellement)")
        for r in range(header + 1, sheet.nrows)
        if sheet.cell_value(r, 2).removesuffix(" (partiellement)") in MASSIFS
    }
    parts: dict[str, list] = {m: [] for m in MASSIFS}
    for f in json.loads(communes)["features"]:
        m = massif_of.get(f["properties"]["code"])
        if m is not None:
            parts[m].append(shape(f["geometry"]).buffer(0))
    features = [
        {
            "type": "Feature",
            "properties": {"massif": m},
            "geometry": rounded(mapping(solid(unary_union(parts[m]).simplify(TOLERANCE, preserve_topology=True)))),
        }
        for m in MASSIFS
    ]
    write(
        "massifs.geojson",
        features,
        "Massifs of the loi Montagne: ANCT, « Les périmètres de massifs » (COG 2021), "
        "https://www.data.gouv.fr/datasets/les-perimetres-de-massifs ; outlines: Etalab, contours "
        "administratifs 2021 (IGN ADMIN EXPRESS), communes simplified to 1,000 m. Licence Ouverte 2.0.",
    )


def departements(outlines: bytes, communes: bytes) -> None:
    people: dict[str, int] = {}
    hectares: dict[str, float] = {}
    for c in json.loads(communes):
        d = c.get("codeDepartement")
        if d and "population" in c and "surface" in c:
            people[d] = people.get(d, 0) + c["population"]
            hectares[d] = hectares.get(d, 0) + c["surface"]
    features = []
    for f in json.loads(outlines)["features"]:
        code = f["properties"]["code"]
        if len(code) > 2:  # (overseas: 971…)
            continue
        geometry = solid(shape(f["geometry"]).simplify(TOLERANCE, preserve_topology=True))
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "code": code,
                    "nom": f["properties"]["nom"],
                    "density": round(people[code] / (hectares[code] / 100)),
                },
                "geometry": rounded(mapping(geometry)),
            }
        )
    write(
        "departements.geojson",
        features,
        "Outlines: Etalab, contours administratifs 2024 (IGN ADMIN EXPRESS), departments simplified "
        "to 1,000 m. Density: each department's communes' municipal population (INSEE) over their "
        f"area, as geo.api.gouv.fr served them on {datetime.date.today().isoformat()}. Licence Ouverte 2.0.",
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
    urls = (MASSIFS_XLS, COMMUNES_2021, DEPARTEMENTS_2024, COMMUNES_POPULATION, query)
    with ThreadPoolExecutor(len(urls)) as pool:
        xls, communes, outlines, population, answer = pool.map(fetch, urls)
    massifs(xls, communes)
    departements(outlines, population)
    oppida(answer)


if __name__ == "__main__":
    main()
