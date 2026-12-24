"""Divided Berlin (tools/atlas.py, notosaurus-atlas-history): West Berlin and East Berlin, asked
by their names on a map of 1949 to 1991's layers, parts of the two Germanies drawn only when
asked. West Berlin's outline is OpenHistoricalMap's (CC0), West Germany's ring lying in East
Germany; East Berlin's what it leaves of today's Berlin (Natural Earth's division, public
domain): its outer edge is today's, East Berlin's own in no source of the atlas. Kept on a grid
of their own, ten times finer than the atlas's: a city fills the map."""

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
