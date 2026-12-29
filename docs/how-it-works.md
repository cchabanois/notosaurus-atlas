# How a map is made

From `#map(...)` in a Typst document to the map on the page: what is prepared once (the
data), what happens as the document compiles (the map function), and what comes out. Each
step names the function or the file that does it.

```mermaid
flowchart TD
    subgraph build["1. Before: tools/atlas.py, once"]
        S["Sources<br/>Natural Earth, Wikidata, CLDR, Maki, OpenHistoricalMap<br/>(release sources)"]
        S --> SH["Shapes simplified together<br/>put on the grid, kept valid"]
        S --> PRE["Worked out ahead<br/>sea ways, name points,<br/>coarse outlines, regions' outline"]
        SH --> ARC[("Archive<br/>atlas.cbor, regions/, rivers.cbor,<br/>reliefs.cbor, waters.cbor, ways.cbor…")]
        PRE --> ARC
    end
    subgraph compile["2. During compilation: map, in the package's .typ files"]
        DOC["#35;map(countries: …, cities: …)"] --> P["Parameters in shape<br/>insets decided"]
        P --> L["Language<br/>the document's or lang:"]
        L --> F["Each name found<br/>refused with what to do"]
        F --> R["Routes and flows<br/>A* over the sea ways"]
        R --> FR["Frame"]
        FR --> PJ["Projection"]
        PJ --> D["Shapes, back to front<br/>cut, thinned, the right outline"]
        D --> Z["Crowded marks<br/>in zoom insets"]
        Z --> N["Names placed<br/>with their halo"]
        N --> AR["Legend, locator, grid's labels,<br/>scale, parallels, insets"]
    end
    ARC -. "read when needed" .-> F
    ARC -. "read when needed" .-> R
    ARC -. "read when needed" .-> D
    AR --> OUT["3. After: PDF, SVG, PNG<br/>Notosaurus: SVG for its cards"]
```

## 1. Before: the data, built once

Nothing is fetched when a map compiles: everything it reads is in the package's archive.

1. **The sources** (`tools/atlas.py`'s docstring, its modules' constants' comments): Natural
   Earth (countries at 1:10m on 1:50m's list, first-level regions, cities, rivers, lakes,
   reliefs, peaks, seas, capes, disputed areas), Wikidata (names in the six languages, reservoirs'
   years, straits and places of history, the peaks that are volcanoes, the peaks and landforms
   Natural Earth lacks, at a point; kept in `tools/atlas-*.json`), Unicode CLDR
   (countries' usual names), OpenHistoricalMap (the past's borders), NOAA's ETOPO 2022 (the
   land's altitude, its 60″ grid, pinned by its sha256 too: `ETOPO_SHA256`); Maki's icons by
   `tools/icons.py` (`icons.json`, committed). Natural Earth's, CLDR's, OpenHistoricalMap's,
   ETOPO's and Maki's files are pinned in the release `sources` (`tools/atlas_sources.py`), so that the
   same atlas is built any day; the CI reads them there alone (`ATLAS_SOURCES_RELEASE_ONLY=1`).
   - Lands as the United Nations recognise them (`RECOGNISED`, Natural Earth's disputed
     areas): Crimea, Western Sahara, the Golan and East Jerusalem taken from their holder and
     given, land, towns and regions, to the country they are recognised to
     (`recognised_countries`, `recognised_regions`, `recognised_places`), before any shape is
     simplified; the past's fills keep Natural Earth's countries as it holds them.
2. **Shapes made light and valid**
   - Shapes that tile the land are simplified together, then put on the atlas's grid together
     (`simplified_together`): today's countries (`finer_countries`), each country's regions
     (`regions`), each past year's states (`past_states`), the coarse outlines (`coarsen`), the
     fine ones (`finer_countries` at `FINE_TOLERANCE`, `fine_regions`). A border two share is
     one line, on the same points.
   - Every point is on the atlas's grid, a hundredth of a degree (`SCALE`), each outline kept
     valid (`set_precision`, `on_grid`: rounding each point alone made rings cross themselves).
   - Rings are stored by delta (`delta`): each point as its difference to the one before. The
     map keeps them so: the geometry plugin reads them back itself as it draws them, Typst only
     where it reads the points itself (`points-of`: a locator, a zone's sides, a frame's fitting).
   - A past layer's rings are stored once for several years (`shared_rings`): each in its
     period's table (`borders/rings-<first year>.cbor`, a state's outline unchanged from one
     year to the next once; two periods, `RING_TABLE`: more would store the coasts again in
     each, a single one be longer to read), the layer giving its index there; the history's `layer` and
     `coarse` put them back, the present's map given each layer as if it held them.
   - The two Berlins (`tools/atlas_parts.py`, the layers from 1950 to 1985): parts of a state (`t`,
     `o` the state), drawn only when asked, their rings (`x`) on a grid ten times finer, thousandths of a
     degree (`exact-ring`): OpenHistoricalMap's West Berlin, and what it leaves of Natural Earth's Berlin.
     West Germany's ring there is West Berlin's (`y`); East Germany lists it as surrounded (`e`), a state
     holding no holes, so that a line between them finds the Wall (`border-between`).
   - France's free and occupied zones (`tools/atlas_parts.py`, the layer of 1942): parts too, the French State's own
     rings cut by the demarcation line, with years of their own (`in`: 1940 to 1942), narrower than their layer's,
     1940 to 1944: `year-borders` leaves them out of another year. Asked with their country (`as`: "Zone libre, France"), a refusal saying that name and
     when they were (`dated-part`).
   - A border two outlines share is stored once (`arced`, TopoJSON's arcs): the rings of a
     country's regions (`regions/<code>.cbor`: units, groups and outline), of its outlines for
     a regional map (`fine/<code>.cbor`: its own, its regions' units, groups, outline and the
     waters it closes, `arced_fine`) and of a past period's table are cut where the rings
     passing by change, each stretch, an arc, stored once, each ring the arcs it is made of
     (`~i`: arc `i` backwards); the map puts each ring back as its file is read (`arced`: the
     geometry plugin's, each ring then by delta as the others), the same points from the same
     first one, the same way round, reading the arcs only up to the last one its rings name. A past period's table holds half as many points so (a border
     between two states, a state's outline from one year to the next where it did not move), a
     country's regions a sixth fewer, its fine outlines some 60 % fewer (a border between two
     départements is their régions' too, often the country's: the countries' `fine/<code>.cbor`
     1.4 MB, not 3 MB), the country's own rings' arcs first (a map drawing the country, not its
     regions, reads only those). Today's countries (`atlas.cbor`) and the coarse outlines stay rings: in arcs, they
     were no lighter.
3. **What would be slow in Typst, worked out here**
   - The sea ways (`seaways`, `ways.cbor`): nodes off the coasts' corners, in narrow
     channels and over the open sea, each joined to those it sees; each city's port; each
     country's nodes and its name point (`name_point`), each past state's nodes too (in its
     `borders/<year>.cbor`); the canals; the straits the grid closes, joined (`joined`).
   - The countries' coarse outlines for world maps (`coarse.cbor`).
   - Each country's fine outline and regions for regional maps (`fine/<code>.cbor`: 0.01°, a
     third of the atlas's tolerance, whatever the country's size; the regions in
     `regions/<code>.cbor`'s order, the waters their outline closes, `h`, another country's land
     taken out: `outer_rings_and_holes`; a far land's outline its country's fine one where it lies,
     `fine_outlines`), `atlas.cbor` listing those it has (`fine`); each river's, lake's, sea's and relief's for them too
     (`fine/rivers.cbor`, `fine/lakes.cbor`, `fine/waters.cbor`, `fine/reliefs.cbor`: one entry a
     place, in its own file's order, empty when it keeps no more points so; `fine_of`, a river's
     line at `fine_tolerance`).
   - A country's outline as its regions make it (each `regions/<code>.cbor`'s `outline`).
   - The elevation's tints (`tools/atlas_elevation.py`, `elevation/<level>.cbor`): at each
     level (`LEVELS`: `coarse` for a world map, `medium` for a continent, `normal` for a
     country), ETOPO's grid averaged to the level's cell, smoothed (a gaussian), doubled
     (bilinear), each class's area (the land at `THRESHOLDS[i]` or higher) traced, its corners
     cut (Chaikin's) and simplified, its specks and pinholes left out, each class within the one
     below, the ice (Natural Earth's glaciated areas and ice shelves) taken out of them, all cut
     to the atlas's own land of that level (a wide frame's coarse outlines, else the countries'
     own: a tint never past the coast drawn); a polygon its box and rings by delta, the medium
     and normal levels cut in cells of 10° (a map unpacks only the polygons near its frame).
     The lowlands' lines looser than the mountains' (`LOWLANDS`, the normal and fine levels):
     the 200 m and 500 m classes simplified more, the fine level's their specks larger left out
     and its 200 m class smoothed wider too (a regional map's 200 m line round every small
     valley told nothing, and was most of the points); the classes from 1,000 m up as accurate
     as the level draws them. The fine level (`FINE`, a regional map's) is ETOPO's own grid (1′,
     the sea at 0 m), smoothed lightly (half a cell; the 200 m class's a cell), tripled
     (bilinear), each class traced (a speck judged by its area as traced, before its corners
     are cut: a small island's heights kept), its corners cut, simplified and its corners
     cut again, within the land a regional map draws (each country's fine outline): made tile by
     tile (`fine_tile`, 5° by 5°, from the grid read 0.25° around it; a build step a band of six
     tiles, `fine_band`), each tile a file of its own (`elevation/fine/<tile>.cbor`: `e5n45`, its
     south-west corner) and `elevation/fine.cbor` their list (each tile's box and name: those
     holding something: a tile of lowlands alone left out, its land drawn in the lowest class's
     tint as any land, draw-land's fill). Two tiles meet without a step: a
     class's edge crossing from one into the other is simplified piece by piece between its
     crossings of the tiles' edges, those kept (`anchored`), and put on the atlas's grid before it
     is cut to the tile, the same in either.
4. **The archive's files**: `atlas.cbor` (countries, cities, lakes, parts of the world),
   `regions/<code>.cbor`, `rivers.cbor`, `reliefs.cbor`, `waters.cbor`, `ways.cbor`,
   `coarse.cbor`, `fine/<code>.cbor`, `names.cbor` (which country a region's name belongs to),
   `elevation/coarse.cbor`, `elevation/medium.cbor`, `elevation/normal.cbor`, `elevation/fine.cbor`
   and `elevation/fine/<tile>.cbor`, `icons.json`. The
   history's archive adds `history.cbor`, `borders/<year>.cbor`, `borders/<year>-coarse.cbor`
   and their periods' tables of rings, `borders/rings-<first year>.cbor` and
   `borders/rings-<first year>-coarse.cbor`. Each is CBOR (`_data`), which Typst reads
   (`cbor`): lighter than JSON's text, packed or not; `icons.json` alone stays JSON, a file
   committed in the package's folder (`tools/icons.py`), its changes read in a diff.

## 2. During compilation: what `map` does

All in `packages/notosaurus-atlas/`; `lib.typ` only exports `map`, `population`,
`atlas-icon` and `map-icons`. `internal.typ` holds `one-map` and `map`, and imports the files
that hold the rest, each importing only those before it:

| File | What it holds |
|---|---|
| `plugin.typ` | the geometry plugin (`geometry-plugin`, loaded here) and its calls, one each, the only ones (`plugin-rings`, `plugin-lines`, `plugin-ways`, `plugin-places`, `plugin-shapes`, `plugin-paged`, `plugin-inside`, `plugin-project`, `plugin-spots-on-land`, `plugin-on-land`, `plugin-sizes`, `plugin-arced`, `plugin-nearest`: each encodes what it is given and reads the answer back), a raw length (`RAW`); its settings, each level built here alone, its keys those its reader reads (`plugin/src/map.rs`: a key missing or unknown refused there, named): the projection (`projection-config`), the page (`page-config`), the clip (`clip-config`) |
| `data.typ` | the archive's files read back (`atlas`, `regions-file`, `arced`, `places-file`; a ring's points where Typst reads them, `points-of`), a past year's borders (`year-layer`, `year-borders`, `coarse-outlines`), a state's rings on a wide frame (`country-outline`: its coarse outline, else its own), the icons' words (`map-icons`) |
| `geometry.typ` | boxes and rings: the antimeridian and the copies across it (`joined`, `unwrapped`, `spread`), `split-as`, `each-through` (groups' points worked out at once), `geo`, `region`, `union`, `within`, `within-rings` (points on land: the geometry plugin's), `edge-points`, `trimmed`, `rounded-hull`, `polyline`, `unit-of`, `head` |
| `names.typ` | names: `fold`, `city-keys`, `country-code`, `what-is`, `qualified`, `name-in`, `label-of`, `nearest-names`, `degrees` (a grid's labels), `map-language` |
| `find.typ` | places by their names: `not-found`, `city-lookup`, `country-lookup`, `region-of`, `region-lookup`, `in-lookup`, `place-found`, `find-places`, `largest-cities` |
| `ways.typ` | a sea route's way over the sea ways (`sea-way`, A\*) |
| `read.typ` | the map's parameters read: colours, GeoJSON of one's own (`geojson-features`, `geojson-by`, `geojson-polygons`, `geojson-lines`, `geojson-crs`), `read-circles`, `read-shades`, `read-options`, `named-items`, `items`, `item-read` (each reader returning what it found and what a lenient map left out), `read-groups`, `read-shown`, `read-zones`, `read-towns`, `read-lines`, `read-moving` (`read-routes`, `read-flows`), `read-labels` |
| `frame.typ` | the frame and the projection: `asked-frame-lookup`, `frame-boxes`, `frame-extent`, `names-room`, `pick-projection`, `plane-of`, `fit-polar`, `fit-conic`, `fit-earth`, `map-projection`, `map-clip`, `map-page`, `map-outlines`, `grid-room`, `map-grid` |
| `labels.typ` | the names: the marks' sizes, `haloed`, `zoom-areas`, `town-labels`, `area-labels`, `flow-curves`, `flow-labels`, `passed-labels`, `country-labels`, `place-names`, `grid-labels` |
| `draw.typ` | the shapes: `hatched` (black-and-white patterns), `map-styles`, `draw-land` (with the elevation's `draw-elevation`, `elevation-level`, `elevation-tiles`) … `draw-marks` |
| `around.typ` | around the map: `atlas-icon`, `population`, `locator-map`, `add-locator`, `zoom-corners`, `zoom-leads`, `add-grid`, `add-scale`, `add-legend` |

1. **The data read.** `atlas.cbor` is read with the first map and kept by Typst's memo for
   the others, handed out by a function, `atlas()` (Typst hashes a function once, a dictionary
   each time it hashes a function naming it: the map's functions, the states (`states()`), the
   sea ways and the places' files handed on so too), a country's rings left by delta (its `r`: the geometry plugin
   reads them back as it draws them); every other file only when a map needs it: `regions/FRA.cbor` for
   France's regions (`regions-file`), `ways.cbor` for a route or a country's name, `coarse.cbor`
   for a wide frame, `fine/FRA.cbor` for a regional map of France (`fine-outline`, `fine-regions`: only the regions the frame meets read back, their arcs and those before them),
   `fine/rivers.cbor` for its rivers (`fine-places`: the places found keep their names, boxes
   and places, their lines and rings the fine ones).
2. **`map` puts its parameters in shape.** A single place becomes a list (`countries:
   "France"`); places asked as `(name: …, label: false)` are read (`read-labels`); its options
   are checked (`read-options`, `read-circles`, `read-shades`). It decides on insets: a country
   asked with far lands (France with Guadeloupe; the United States, whose Alaska and Hawaii are
   states like the others, always) is one map for the country and a small one for each far land, each
   drawn by `one-map`. `one-map` is a short list of stages, each a function of its
   own that takes what the ones before found (a dictionary, `m`) and adds what it finds; the
   function of each stage below is named in brackets.
3. **The language** (`map-language`). `one-map` takes the document's (`text.lang`) or
   `lang:`. Every name is written in it (`label-of`, `name-in`), however it was typed.
4. **Each name found in the atlas, never guessed**
   - A country by any of its names in the six languages or its ISO code, three letters or two,
     a code never another country's name (`"RU"` Russia, not « RU », the United Kingdom in
     Spanish) (`country-lookup`).
   - A city among the map's countries first (`city-indices`, `city-lookup`), found through the
     cities' names' index (`city-keys`, made once a document); a homonym far from them is
     refused ("Brest" on a map of France is Brittany's).
   - A region among the countries shown (`region-of`).
   - Rivers, reliefs and waters by their names, the nearest the countries shown first; a lake
     with its word for lake too (`"lac Tchad"`, `"lago di Garda"`: the build's `lake_keys`).
   - A name the atlas lacks stops the map with what to do instead: the nearest names, the
     country to add, the right parameter (`what-is`).
   - A GeoJSON of one's own (`shape:` of a zone, a line, points, the shades) is read as the
     document gives it (`json(…)`): its features, each its properties and its parts
     (`geojson-features`), grouped by a property when `key` asks (`geojson-by`: a zone or a
     shade each value); longitudes and latitudes in WGS 84, a projection's meters or another
     `crs` refused, said (`geojson-crs`).
   - In `one-map`: `read-shown` (the shades' classes, their shapes of one's own too),
     `read-zones`, `area-colours`, `read-towns` (cities, circles' cities, points, a shape's
     Points), `read-lines`, `find-places` (regions, rivers, reliefs, waters).
5. **Routes and flows** (`read-moving`: `read-routes`, `read-flows`; their colours
   `route-colours`). A sea route is the shortest way over the sea ways' graph (A\*) from port
   to port through the places asked; a canal only when it is named. A land route goes
   straight from place to place. A flow is a curved arrow from one end to the other, as wide
   as its value.
6. **The frame.** The boxes of everything asked are joined, a margin added (a tenth; points
   and lines alone a few degrees at least, areas grown the less the more they span), the frame
   never a thin strip; `frame:` imposes its own; with routes, the
   frame grows until the names of the places they pass fit (`frame-boxes`, `asked-frame-lookup`,
   `frame-extent`, `names-room`).
7. **The projection.** Equirectangular around the frame's middle latitude (longitudes
   shortened by its cosine: true enough for a country); with `pole:`, azimuthal equidistant
   around the pole; on a large frame of the middle latitudes (`ALBERS`: what is shown 20° by
   30° at least, its middle between 20° and 75°, its edges 10° off the equator) or asked
   (`projection: "albers"`), an Albers equal-area conic, its standard parallels a sixth of the
   frame's latitudes in from its edges, its middle meridian the frame's, framed on each box's
   middle parallel and meridian as drawn (a frame asked, Europe, on the coarse outlines of the
   countries whose middle it holds and the cities asked in it too: Portugal and Lisbon, its
   western edge's meridian further west the further south), its inverse (`unflat`) giving the frame's latitudes and
   longitudes (`frame`: what is near the frame, the locator, the grid's lines; a name's spots on
   its land the plugin's own copy); on another continent the conic leaves (`LAMBERT`: what is shown 30° by 30°
   at least, less than the world), Lambert's azimuthal equal-area centred on the frame, framed
   as the conic's (a frame asked, Asia, on the coarse outlines of the countries whose middle it
   holds), a ring round the point opposite its middle left out (`before`), the grid's
   meridians unlabelled on an edge a pole lies near; on the world (`EARTH`: 200° of longitude shown, not routes or flows framed
   across the Pacific), Equal Earth, centred on Greenwich, the world's longitudes, its inverse by
   Newton's method, a ring the atlas keeps beyond the 180th meridian (Chukotka's) cut there and
   its part beyond drawn at the other edge (`wrapped`), the oval's edge drawn, white beyond
   (`draw-world-edge`). Points are projected by the geometry plugin (`plugin/src/`: [its README](../plugin/README.md)), a layer's in one call (`flats`, `pages`), never a call a point. One scale, points per atlas unit, fits the frame in `width` × `height`
   (`map-projection`; the outlines' clipping and thinning `map-clip`, a point's place on the
   page `map-page`, the countries' outlines `map-outlines`). The plugin is told the map by
   levels, each built by `plugin.typ`: the projection (`map-projection`'s, `project`'s), the page
   (`map-projection`'s too, the projection with it: `paged`'s and `inside`'s), the clip
   (`map-clip`'s, the page with it: the other calls'); each call reads the levels it needs and
   refuses a setting missing or one it doesn't know, named. `pick-projection` says which
   (`projection`, pure: what is shown's boxes and what is asked, no data read) and its family,
   what the others draw by (`family`: `equirectangular`, `polar`, `curved`; `plane` when not
   equirectangular); `plane-of` its formulas, `fit-polar`, `fit-conic` and `fit-earth` its frame;
   what one projection asks of the rest is a field, not its name tested (`world-edge`,
   `stretched`, `antipode`): equirectangular, a point's
   longitude shortened by `k`, the world drawn a turn east or west too where routes cross it
   (`spans`); a projection of its own (`plane`), each point put on its plane (`flats`), a long
   side cut every degree first (the plugin's `densified`: a parallel, a border along one, drawn as the curve it
   is there), the outlines cut to the frame on that plane, never copied round the world. What
   is the pole's own (its distance, its circles, `sign`) asks `pole`. The spans the rule weighs
   are what is shown's, across the 180th meridian the short way round (`spread`); what reaches a
   pole (`POLAR`, Antarctica) is on no plane by itself (a frame's latitudes stop at `LAT-MOST`): on `projection: auto`, centred on that
   pole (`map-projection` sets `pole`, `one-map` takes it back); a small frame asked on a plane
   (`SMALL-PLANE`) keeps frame-extent's room. Equal Earth's `frame` is its page's, its edges
   back on the atlas (`unflat`). A route across the meridian opposite a plane's middle
   (`middle-x`) is cut there, each piece on its side (`seam-pieces`, pure); the grid's meridians stop
   at 80° but every 30° or so, a pole sought on the middle meridian; the scale bar is true along
   the middle parallel (Equal Earth's stretch there).
8. **The shapes, from the back to the front**: the sea; the land around in grey; the
   countries asked in white (with `elevation: true`, all of it in the lowest class's tint, a
   zone's countries too, each
   class over it, then the countries around veiled (`ELEVATION-VEIL`; a shown country's ring lying
   in one of theirs, Lesotho in South Africa, left out of its veil, filled even-odd: its points
   inside that ring, not merely within the country's box), their borders over
   the tints: `draw-elevation`, its level by the map's scale, `elevation-level`; a country's
   fill and border from one pass through the projection, `ring-parts`; a class's polygons
   with their holes, `shape-paths`, thinned on the atlas's grid before the projection); groups, regions, the shades' shapes of one's own and zones in colour; lakes; reliefs tinted;
   rivers; routes and flows; the zoom insets' rectangles, proportional circles; icons, peaks,
   points and cities, the larger under the smaller (`draw-land`,
   `draw-regions`, `draw-shaded-shapes`, `draw-zones`, `draw-outlines`, `draw-circles`, `draw-waters`,
   `draw-grid`, `draw-parallels`, `draw-routes`, `draw-flows`, `draw-marks`). Every outline, a
   layer's at once (`map-clip`'s `rings`: one call to the geometry plugin, each ring drawn in its
   order, in its own fill and stroke or its layer's):
   - cut to the frame, a little beyond (what isn't seen isn't drawn);
   - thinned (the plugin's `thinned`): one point for each point-square cell of the page, the same whoever
     draws it, so that two neighbours' common border is drawn on the same points;
   - the right one: the coarse outline on a frame of 120° or more (`COARSE`); the fine one (and
     the regions' fine rings) on a regional map, the atlas's tolerance, 0.03°, at least
     `FINE-FROM` (0.75 pt) on the page; the regions' outline when the country's regions are
     drawn; a far land drawn once, on its own outline.
9. **The zoom insets** (`zoom-areas`). Marks too close to be told apart (a dot, a peak's ▲, an
   icon whose centre is nearer another's than their sizes and the gap a name keeps from its
   dot) are grouped; each group (two at most, the most crowded first, ten places each at most)
   gets an inset of its own, four times the map's scale or more, its marks four times that distance apart, as far as
   its frame holds them all (twice the map's scale at least, else none; ×20 at most, never finer
   than 1:2,000,000, `zoom-times` and `zoom-finest`: towns too close even so are one
   agglomeration on the map, one dot, their names joined, « Valparaíso – Viña del Mar »): its marks, and any
   other in its frame, leave the map for it but its main place (its most populated town), their
   area a rectangle there of the inset's extent and proportions (one too small to see grown whole
   to 6 pt across its narrower side at least), a letter beside it placed as a name (a group too
   wide for its two nearest to be told apart leaves its farthest to the map).
   Each is titled by its letter and the smallest region holding its places (else its largest
   town), how much it enlarges (×N) in its corner, a scale bar with `scale: true`; in a corner,
   two thin lines lead to it from its rectangle (`zoom-leads`). The inset is a map of its own
   (`one-map` given that frame and those places), its other places drawn, their names left to
   the map, no legend, its regions' borders and the atlas's rivers under its places
   (`draw-context`); placed in a corner of the map that hides nothing it is about
   (`zoom-corners`), else under it. `zoom: false` makes none; places named, one of them and
   those crowding them.
10. **The names.** Each place offers a few dozen positions (beside a city's dot, on a
   country's land…); the first that touches no other name, dot or stroke is kept, a grid on
   the page comparing a name with its neighbours only. Cities', regions' and the countries
   asked's names are always written; a relief's, a river's or a sea's that would lie over
   another name is left out, placed after the names always written so that it gives way to them.
   Each name is drawn with a white halo (`haloed`). The names
   wanted: `town-labels`, `area-labels`, `flow-labels` (after `flow-curves`), `passed-labels`,
   `countries-to-name` and `country-labels`; placed by `place-names`, each name's spots
   `label-tries`.
11. **Around the map**: the legend under it (groups, zones, routes, flows, lines, icons,
    circles: `add-legend`); if asked, a locator map in a corner (`add-locator`, `locator-map`),
    a scale bar (`add-scale`), the parallels; a grid's meridians and parallels (`map-grid`, its
    step; `draw-grid`), its labels outside a frame round the map (`add-grid`, the room
    `grid-room` keeps for them; a polar map's parallels' on it, `grid-labels`); the insets under
    the main map, the far lands' then the zooms' (none with a grid of its own; a zoom inset in a
    corner lies within the grid's frame, its labels outside it), in one grid.

## 3. After: what comes out

- For Typst, a map is plain content (shapes and text) a document places like an image: a
  PDF, an SVG or a PNG.
- Notosaurus compiles each map figure to SVG for its cards, the atlas pinned in its
  `atlas.lock.json`.
- notosaurus-atlas-history draws nothing of its own: its `map` is today's given the borders
  of the year asked (`year:`, `borders`); everything else is the same.

## Where to look next

- Every parameter: [the package's README](../packages/notosaurus-atlas/README.md) and the
  [manual](https://cchabanois.github.io/notosaurus-atlas/manual.pdf).
- Every source and build step: `tools/atlas.py`'s docstring (and which of `tools/atlas_*.py`
  holds what).
- The functions above, their comments: `packages/notosaurus-atlas/`, in the file the table of
  section 2 names.
