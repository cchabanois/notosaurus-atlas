"""The parts of a past state (tools/atlas.py, notosaurus-atlas-history), asked by their names and
drawn only then.

Divided Berlin: West Berlin and East Berlin, on a map of 1949 to 1989's layers. West Berlin's
outline is OpenHistoricalMap's (CC0), West Germany's ring lying in East Germany; East Berlin's what
it leaves of today's Berlin (Natural Earth's division, public domain): its outer edge is today's,
East Berlin's own in no source of the atlas. Kept on a grid of their own, ten times finer than the
atlas's: a city fills the map.

France's free and occupied zones, on each side of the demarcation line, in the years they existed
only."""

import shapely
from atlas_names import fold, tagged
from atlas_past import ohm_shapes, on
from atlas_shapes import SCALE, parts
from shapely.ops import polygonize, polylabel

PARTS_SCALE = 10 * SCALE  # (thousandths of a degree, some 100 m: data.typ's exact-ring)
# A point of each: the Zoo, the Alexanderplatz
WEST, EAST = shapely.Point(13.33, 52.51), shapely.Point(13.41, 52.52)
# Their names: Wikidata's labels in the page's languages (Q56036, Q56037; CC0), then its aliases
# and the languages' other usual ones
NAMES = {
    "west": (
        {
            "fr": "Berlin-Ouest", "en": "West Berlin", "de": "West-Berlin",
            "es": "Berlín Oeste", "it": "Berlino Ovest", "pt": "Berlim Ocidental",
        },
        ("Westberlin", "Berlin (West)", "Berlin West", "Berlín Occidental", "Berlim Oeste"),
    ),
    "east": (
        {
            "fr": "Berlin-Est", "en": "East Berlin", "de": "Ost-Berlin",
            "es": "Berlín Este", "it": "Berlino Est", "pt": "Berlim Leste",
        },
        ("Ostberlin", "Berlin (Ost)", "Berlin Ost", "Berlín Oriental", "Berlim Oriental"),
    ),
}  # fmt: skip


def berlin_rings(data: dict, admin1: dict, day: str) -> dict[str, list]:
    """West Berlin's and East Berlin's rings on `day` ({"west", "east"}: each its points in
    PARTS_SCALE's units, not closed), OHM's states `data`; none when no state of that day has
    West Berlin as a land of its own (before the two Germanies). Their border the same points
    in both."""
    grid = 1 / PARTS_SCALE
    west = [
        shapely.Polygon(p.exterior)
        for tags, made in ohm_shapes(data)
        if on(tags, day)
        for p in parts(made)
        if p.geom_type == "Polygon" and p.area < 1 and p.contains(WEST) and not p.contains(EAST)
    ]
    if not west:
        return {}
    (today,) = (
        shapely.make_valid(shapely.geometry.shape(f["geometry"]))
        for f in admin1["features"]
        if f["properties"]["iso_3166_2"] == "DE-BE"
    )
    # (cut into faces by the two outlines, each point where they cross in both)
    lines = shapely.union_all([west[0].boundary, today.boundary], grid_size=grid)
    faces = list(polygonize(parts(lines)))
    found = {
        # (West Berlin whole: it reaches out of today's Berlin here and there, some 8 km² in all)
        # (its main piece: a corner the grid pinches off left out)
        "west": max(
            parts(shapely.union_all([f for f in faces if west[0].contains(f.representative_point())])),
            key=lambda g: g.area,
        ),
        "east": next(f for f in faces if f.contains(EAST)),
    }
    return {
        name: [[round(x * PARTS_SCALE), round(y * PARTS_SCALE)] for x, y in f.exterior.coords[:-1]]
        for name, f in found.items()
    }


def with_berlin(layer: dict, rings: dict[str, list]) -> dict:
    """A past layer (`past_states`') with its two Berlins, `berlin_rings`' (none: the layer as it
    is): each a state "t" (a part: drawn, named and framed only when asked), "o" the state it is
    part of, "x" its ring on the finer grid ("r" none: data.typ's year-borders puts it there).
    West Germany's own ring there is that one ("y": the parts whose rings are its own), East
    Germany's outline goes round it ("e": the parts it surrounds; a state holds no holes)."""
    if not rings:
        return layer
    countries = dict(layer["countries"])

    def ring_shape(ring):
        return shapely.make_valid(shapely.Polygon([(x / SCALE, y / SCALE) for x, y in ring]))

    # (the state whose small ring holds the Zoo; the one whose ring holds the Alexanderplatz)
    (west_of,) = (
        code
        for code, c in countries.items()
        if any(len(r) > 2 and (g := ring_shape(r)).area < 1 and g.contains(WEST) for r in c["r"])
    )
    (east_of,) = (
        code for code, c in countries.items() if any(len(r) > 2 and ring_shape(r).contains(EAST) for r in c["r"])
    )
    codes = {"west": f"{layer['year']}-west-berlin", "east": f"{layer['year']}-east-berlin"}
    for name, of in (("west", west_of), ("east", east_of)):
        in_languages, others = NAMES[name]
        points = [(x / PARTS_SCALE, y / PARTS_SCALE) for x, y in rings[name]]
        x0, y0, x1, y1 = shapely.Polygon(points).bounds
        box = [int(x0 * SCALE), int(y0 * SCALE), int(x1 * SCALE) + 1, int(y1 * SCALE) + 1]
        inmost = polylabel(shapely.Polygon(points), tolerance=0.001)
        all_names = list(dict.fromkeys([*in_languages.values(), *others]))
        entry = {
            "n": all_names, "at": [round(inmost.x * SCALE), round(inmost.y * SCALE)],
            "k": sorted({fold(n) for n in all_names}), "b": box, "f": box, "r": [], "t": 1, "o": of, "x": [rings[name]],
        }  # fmt: skip
        countries[codes[name]] = tagged(entry, in_languages)
    own = countries[west_of]
    kept = [r for r in own["r"] if not (len(r) > 2 and (g := ring_shape(r)).area < 1 and g.contains(WEST))]
    countries[west_of] = own | {"r": kept, "y": [codes["west"]]}
    countries[east_of] = countries[east_of] | {"e": [codes["west"]]}
    return layer | {"countries": countries}


# The demarcation line of the armistice of 22 June 1940, from Spain to Switzerland (the Département
# de l'Ain's data, from the armistice's documents and the maps of the time: Licence Ouverte 2.0,
# compatible with CC BY; credited in the history package's NOTICE)
DEMARCATION = "demarcation-line.geojson"
DEMARCATION_URL = "https://departement-ain.opendata.arcgis.com/api/download/v1/items/73760b9eff0849f6afedc3d8b68b98ce/geojson?layers=5"
ZONES_LAYER = 1942  # (the layer, 1940 to 1944, its day before the free zone's end)
ZONES_YEARS = [1940, 1942]  # the free zone invaded on 11 November 1942: neither asked of 1943 or 1944
ZONES_TOLERANCE = 0.01  # degrees: the line simplified, three times finer than a state's border
METROPOLE = shapely.box(-6, 41, 10, 52)  # (the state's rings elsewhere, its colonies', in neither)
# From the line's end back to its start, round the free zone: Geneva, its lake, Corsica's east, Spain
BY_THE_SOUTH = ((6.15, 46.2), (6.3, 46.45), (20, 46.45), (20, 35), (-1.31, 35))
PARIS, VICHY = shapely.Point(2.35, 48.85), shapely.Point(3.43, 46.13)
FRANCE = ("France", "France", "Frankreich", "Francia", "Francia", "França")  # (fr, en, de, es, it, pt)
# (their other names in the same order of languages, or none)
ZONES = {
    "free": (
        {
            "fr": "Zone libre", "en": "Free Zone", "de": "Freie Zone",
            "es": "Zona libre", "it": "Zona libera", "pt": "Zona livre",
        },
        (
            "Zone non occupée", "Unoccupied Zone", "Unbesetzte Zone",
            "Zona no ocupada", "Zona non occupata", "Zona não ocupada",
        ),
    ),
    "occupied": (
        {
            "fr": "Zone occupée", "en": "Occupied Zone", "de": "Besetzte Zone",
            "es": "Zona ocupada", "it": "Zona occupata", "pt": "Zona ocupada",
        },
        (),
    ),
}  # fmt: skip


def with_zones(layer: dict, line: dict) -> dict:
    """The layer of 1942 with France's two zones, each a state "t" as the two Berlins (drawn,
    named and framed only when asked), "o" the French State, "in" the years it is asked of, "as" the
    names it is asked by, its country said (its own, "n", what the map writes): the
    state's own rings in Europe cut by the demarcation line (`line`, GeoJSON), so that a zone's
    outer edge is the state's; an island (Corsica) in the zone on its side. What the Reich annexed
    (Alsace, Moselle) and what Brussels administered (Nord, Pas-de-Calais) are other states'
    there: in neither. Another layer as it is."""
    if layer["year"] != ZONES_LAYER:
        return layer
    countries = dict(layer["countries"])
    shapes = {
        code: [
            p
            for r in c["r"]
            if len(r) > 2
            for p in parts(shapely.make_valid(shapely.Polygon([(x / SCALE, y / SCALE) for x, y in r])))
            if p.geom_type == "Polygon" and METROPOLE.contains(p)
        ]
        for code, c in countries.items()
    }
    ((of, main),) = ((code, p) for code, ps in shapes.items() for p in ps if p.contains(PARIS) and p.contains(VICHY))
    grid = 1 / PARTS_SCALE
    (feature,) = line["features"]
    drawn = shapely.geometry.shape(feature["geometry"]).simplify(ZONES_TOLERANCE)
    # (its ends drawn on across the border, the state's outline being simplified)
    (a, b), (y, z) = drawn.coords[:2], drawn.coords[-2:]

    def longer(p, q):
        d = shapely.Point(p).distance(shapely.Point(q)) * 10  # (a tenth of a degree more)
        return (q[0] + (q[0] - p[0]) / d, q[1] + (q[1] - p[1]) / d)

    drawn = shapely.LineString([longer(b, a), *drawn.coords, longer(y, z)])
    faces = [
        f
        for f in polygonize(parts(shapely.union_all([main.exterior, drawn], grid_size=grid)))
        if main.contains(f.representative_point())
    ]
    # (each piece on the line's side it lies: the free zone's, round by the south; a piece the
    # state's outline, simplified, pinches off (the Pays de Gex) with its side, never the nearest)
    south = shapely.make_valid(shapely.Polygon([*drawn.coords, *BY_THE_SOUTH]))
    found = {"free": [], "occupied": []}
    for piece in [*faces, *(p for p in shapes[of] if p is not main)]:
        found["free" if south.contains(piece.representative_point()) else "occupied"].append(piece)
    for name, pieces in found.items():
        in_languages, others = ZONES[name]
        rings = [[[round(x * PARTS_SCALE), round(y * PARTS_SCALE)] for x, y in f.exterior.coords[:-1]] for f in pieces]
        x0, y0, x1, y1 = shapely.union_all(pieces).bounds
        box = [round(x0 * SCALE), round(y0 * SCALE), round(x1 * SCALE), round(y1 * SCALE)]
        inmost = polylabel(max(pieces, key=lambda p: p.area), tolerance=0.01)
        all_names = list(dict.fromkeys([*in_languages.values(), *others]))
        # (asked with its country, "Zone occupée, France": others were occupied then)
        listed = [*in_languages.values(), *others]
        asked = [f"{n}, {FRANCE[i % len(FRANCE)]}" for i, n in enumerate(listed)]
        entry = {
            "n": all_names, "at": [round(inmost.x * SCALE), round(inmost.y * SCALE)],
            "k": sorted({fold(n) for n in asked}), "b": box, "f": box, "r": [], "t": 1, "o": of, "x": rings,
            "in": ZONES_YEARS, "as": asked,
        }  # fmt: skip
        countries[f"{ZONES_LAYER}-{name}-zone"] = tagged(entry, in_languages)
    return layer | {"countries": countries}
