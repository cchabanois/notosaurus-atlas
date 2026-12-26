# Changelog

All notable changes to notosaurus-atlas and notosaurus-atlas-history (one version for both). The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Updated by hand before
each release: a release's notes on GitHub are its section here (`tools/changelog_section.py`).
Versions up to 0.21.0: their release notes on GitHub.

## [0.31.0]

### Added

- `lines`: `between`, the places on each side of a line, drawn all along the border they share (`between: (("West Germany", "Austria"), ("East Germany", "Czechoslovakia", "Hungary"))`, the Iron Curtain): countries, the states of a past year, regions of a country shown, or a list of them. Two sides sharing no border are refused.
- `lines`: `through` takes cities by their names, mixed with coordinates (`through: ("Paris", "Lyon", (44.93, 4.89), "Marseille")`), straight from one to the next; `color`, one of the ten named, in place of the style's own.
- Two more layers of borders: August 1939, the eve of the war (`year: 1939`: Poland whole, Bohemia-Moravia and Memel the Reich's), and December 1990 (`year: 1990` or `1991`: Germany one again, Yemen one, Namibia independent, the Soviet Union still there; 1991 drawn as December 1990, before Croatia's and Slovenia's independence).
- Divided Berlin on a map of 1949 to 1989: `"West Berlin"` and `"East Berlin"` by their names, in the map's six languages, drawn only when asked, a map of them alone framed on the city; the Berlin Wall as a line `between` West Berlin and East Germany (all round West Berlin) or between the two Berlins (the part through the city). East Berlin's outer edge, today's Berlin's, is approximate.

### Changed

- Maps of 1939, 1990 and 1991 change: 1939 was drawn with 1942's borders, without Poland, 1990 and 1991 with 1985's, two Germanies. 1942's borders now stand for 1940 to 1944, 1985's for 1979 to 1989.
- West Berlin's outline ten times finer on every map of 1949 to 1989, its zoom inset less angular.

### Fixed

- East Prussia drawn as the Reich's on the maps of 1919 to 1938, no longer left gray with no name.
- Rivers reach the sea the map draws, no longer ending inland where Natural Earth's finer coast begins: the Garonne (16 km short of the Gironde), the St. Lawrence (missing from Cornwall to Quebec), the Elbe (stopped at Hamburg), the Rhône (at Arles), the Congo, the Niger, the Gambia… 167 river ends drawn on, along the middle of Natural Earth's water.
- A water that a country's fine outline closes (the Garonne below Bordeaux, Ringkøbing Fjord, lagoons of the Mediterranean) drawn as water on a regional map, outlined as a lake is, no longer as land.

## [0.30.0]

### Added

- `projection`: `auto` (the default: see Changed), `"equirectangular"`, `"albers"`, `"lambert"` or `"equal-earth"`; a polar map's projection stays azimuthal (`"albers"`, `"lambert"` and `"equal-earth"` refused with `pole`).
- `elevation: true`: the land in tints of its altitude (under 200 m, 200–500, 500–1,000, 1,000–2,000, 2,000–3,000, over 3,000 m; glaciers and ice sheets white), from NOAA's ETOPO 2022 (CC0) at the map's scale, as finely as its coasts on a regional map (the 200 m and 500 m lines smoother than the mountains'), small islands keeping their heights (Tahiti, Mount Pelée); its legend in the page's language, once for the map and its far lands' insets, grays with `print: "bw"`. Regions asked are outlined, zones keep their dashed line, a flow's end of several countries (the Maghreb) its outline, and reliefs their name; refused with groups or shades.
- `grid: true` or a step in degrees (`grid: 10`): meridians and parallels labelled in degrees on the map's edges, the hemisphere's letter in the map's language (`5° O` in French, `5° W` in English); `true` picks a step drawing ten lines or fewer.
- `zoom`: places too close to be told apart (cities' dots, icons, peaks) enlarged in an inset titled by their region ("Île-de-France", "Campanie"), its regions' borders and rivers drawn, in a free corner of the map or under it; `auto` by default (two insets at most), `false` none, or the places named (`zoom: "Paris"`, `("Versailles", "Chartres")`).
- GeoJSON of one's own beyond a single zone or line: its Points as points (`points: ((shape: json("sites.geojson"), key: "name", icon: …),)`), a zone for each value of a property (`zones: ((shape: …, key: "climate"),)`), and a choropleth of its features (`shades: (shape: …, values: ("A": 10, …))` by their name, or `value: "density"`, the property holding each one's value).
- A GeoJSON in another coordinate system than WGS 84 (Lambert-93, Web Mercator) refused with how to export it in EPSG:4326 (QGIS, ogr2ogr).
- Peaks and volcanoes in `reliefs` (Natural Earth's, and some Wikidata adds: Vesuvius, Ventoux, puy de Dôme…), with or without the word for mountain ("Etna", "mont Etna", "Kilimandjaro"): a brown ▲, a volcano's red with its top cut; the higher of two sharing a name ("La Soufrière": Guadeloupe's).
- Landforms with no outline in `reliefs`, their name at their point: the Armorican Massif, the Paris Basin, the Po Valley, Camargue, the Black Forest, the Scottish Highlands… (17); "Amazonie", "Grand Rift" and "mer d'Aral" found.
- 26 sites lessons name that are no towns, drawn as the places of history: Lascaux, Chauvet, Carnac, Stonehenge, Knossos, Machu Picchu, Mont-Saint-Michel, Lepanto ("Lépante"), Gorée, Pearl Harbor, Omaha Beach, Chernobyl, Roissy, Fos-sur-Mer, La Défense, Kourou, Silicon Valley…

### Changed

- **Large maps on equal-area projections** (`projection: auto`), their areas true for `shades` and `circles`: the world on Equal Earth (an oval centered on Greenwich); a large frame of the middle latitudes on an Albers conic (Russia, Canada, the United States, Europe, China); another continent on Lambert's azimuthal equal-area (Africa, South America, Asia whole, Australia); what reaches a pole (Antarctica) centered on it. A frame asked is shown whole, its countries and the cities asked in it (Portugal and Lisbon on Europe's). A country, a region, a world of routes across the Pacific stay equirectangular. Every such map changes: `projection: "equirectangular"` draws it as earlier versions did. A zoom asked by its places needs an equirectangular map (refused with another projection asked; `auto` takes equirectangular then).
- Regional maps (a frame of 9° or less: a region, an island, a small country) drawn on finer outlines (0.01°, not 0.03°): their coasts, borders, rivers, seas and reliefs (Brittany's coast, Corsica, the Peloponnese, the Loire's meanders); a country's far lands (Alaska, Svalbard, Kaliningrad) on their own map or in an inset too. A country's whole map is drawn as before.
- World maps, polar maps and frames of 120° or more drawn on outlines simplified at 0.15° (0.4° before): a polar map of Norway and Iceland, Asia on a page no longer angular.
- A map whose places are too close to be told apart (cities' dots, icons, peaks) gets zoom insets without asking (`zoom: auto`, the default; two at most, none enlarging less than 2×): `zoom: false` draws it as before.
- Areas framed close: a small country's or a region's areas (Belgium, Austria, Brittany's) fill their map, no longer a square of 4° at least; a city or points alone keep their region around them.
- A lenient map lists in its metadata a group or a zone it left with nothing (kind `"group"` or `"zone"`), as it did a route or a flow.
- **Maps compiled about four times as fast**: the examples of 0.26.1, compiled with each version (Typst 0.15.1, an Intel i7-9700K), take 10.3 s in all, not 40.1 s, each 2.7 to 6.2 times faster (Europe in 1914 0.75 s, not 3.1; France 0.32 s, not 1.45; the Arctic 0.35 s, not 2.1). A name the atlas lacks is refused with the nearest ones at once ("golfe de Gascogn" in 0.4 s, as long as the map drawn).
- The map's geometry (projections, clipping to the frame, thinning, which of a name's spots are on land, the nearest names) worked out by a WebAssembly plugin, `geometry.wasm` (232 kB), built from the repository's `plugin/` (Rust, MIT License); the code of others compiled into it (Rust's standard library, dlmalloc, libm, unicode-segmentation) under the MIT License too, their notices in `LICENSE-Rust`.
- notosaurus-atlas heavier, its elevation and fine outlines: 7.4 MB compressed (3.2 MB in 0.26.1), 13.5 MB unpacked (6.2 MB).

### Fixed

- Rivers: no more "Rhne", a 1 km piece of the Rhône at Lake Geneva offered as a river of its own. Natural Earth's misspelt pieces of a river join it: the Faxälven, the Kokemäenjoki and the Ähtävänjoki drawn whole, no longer split into "Faxa", "Kokemaen" and "Ahtavan". A river too short for any map to draw is left out (a 300 m "Msta" beside Lake Ladoga).
- A point at a state of the map's own year (`year: 1914, points: ((at: "Austria-Hungary"),)`) refused with the right advice (the state goes in `countries`, a group's countries or a flow's ends), no longer told to pick "a year of its time" the map already has.
- The live demo draws the map's icons (a point's, the legend's): every one was left empty.
- A map's shapes where their points say, whatever the document's alignment or direction: in a cell or a block aligned `horizon` or `bottom` (a grid's), a land crossing the map's bottom edge was raised, Spain's border showing above France's along the Pyrenees, Sardinia over Corsica's tip, and a legend's line or arrow lowered; in a text right to left, every shape was pushed against the right edge.
- A country lying in another drawn over it, whatever the groups' order: Lesotho in South Africa, West Berlin in East Germany, Brussels in Flanders; on the past maps, Berlin's sectors in the Soviet zone and the small German states in Prussia now show.
- No dot hides an icon's or a peak's mark (icons drawn first, then rings and peaks, then dots); names kept apart by their letters, descenders included (Kilimandjaro's j no longer over Grand Rift).
- An enclave's outline kept fine: West Berlin drawn as it was, not a trapezoid of six points.
- A GeoJSON mixing kinds (an export's Polygons and Points) keeps those a zone or a line takes, no longer refused whole; a line of one point or a polygon of fewer than three points refused with its own message.
- A year written as text, or a pole other than "north" or "south", refused with its own message whatever else the map asks (it gave "cannot compare string and integer").
- Groups, zones, routes, flows, points, lines, cities, and an item's countries, regions or places given as something other than a list or one item refused with their form, no longer a raw Typst error.
- A flow whose legend is content (`legend: [Oil]`) drawn, as a route's already was.
- `width` and `height` other than a length on the page more than 0pt (`0pt`, a negative length, `auto`, a ratio, `em`), or leaving no room within the grid's labels or for the insets under the map, refused with their own message (it gave "cannot divide by zero", or drew the map mirrored).

## [0.26.1]

### Added

- Every populated place of Natural Earth: 7,414 cities (4,556 before), Versailles, Calais, Troyes, Inverness, Dover found; a name of two (`"Londonderry/Derry"`) found by each part.
- `lenient: true`: what the map would refuse (an unknown country, city, region, river, a route's or a flow's place, the frame, a color not in the palette, an unknown key or icon) left out, the rest drawn; each listed in the map's metadata (`typst query doc.typ "<notosaurus-atlas-left-out>"`) with the message the map would stop with.

## [0.26.0]

### Added

- A point at a country (`(at: "France", icon: …)`): its icon where the map writes the country's name; with an `icon-set` of one's own, a flag on each (flagada, as the README shows).
- `shades`: up to 9 classes (8 `breaks`), 6 in black and white, where grays further apart are not told apart.
- `shades`' `center`: a value the classes diverge from (an average, zero, a threshold), the classes under it red and those over it blue (ColorBrewer's RdBu), each darker the further from it; in black and white, grays under it and lined grays over it.
- Two colors after Okabe and Ito's eight: `"purple"` and `"gray"` (`"grey"` too). A map takes ten groups and zones, ten routes and kinds of flows; each new color has its own pattern in black and white. A map of eight groups or fewer keeps its colors.

### Changed

- American English, as Typst writes it: the READMEs, the manual, the refusals and the demo say `color`, `center` and `print: "color"`. The British spellings (`colour`, `centre`, `print: "colour"`) are still taken and draw the same map; both in one item are refused.
- `shades`' colors turn from pale yellow to orange, red and dark brown, so that nine classes differ in hue as well as in lightness: every map with `shades` changes color.
- notosaurus-atlas is on Typst Universe: its README imports it (`#import "@preview/notosaurus-atlas:…"`); notosaurus-atlas-history is still unpacked as a local package.

### Fixed

- `shades`: no ring around a country too small to see. A world map of every country's value had some sixty, covering it; each country is now drawn as it is. A group's country keeps its ring.
- The parallels' names at 7.5 pt (6.5 pt before), as the rivers': no text on a map under 7 pt.

## [0.25.1]

### Changed

- The packages' descriptions, as Typst Universe lists them: "Draw maps of countries, cities and seas from their names." and "Draw maps with the borders of any year from 1815 to 1991."

## [0.25.0]

### Added

- `detail`: the least distance on the page between two points of an outline (1pt by default); a figure kept light, for a phone or a web page, at `2pt`.

### Changed

- Lakes and lands around too small to see on the page left out: a large country's map lighter, nothing seen lost.
- A heavy map drawn in a fifth of the memory (an outline's points in loops): a continent's map compiles within a modest limit.

### Fixed

- Sea routes found again from nearly every port (61 cut off from the open sea in 0.24.0, 6 now, behind a lagoon or inland): the sea ways joined at 1:10m, each direction's nearest node however far, a node each side of a fjord's bend.

## [0.24.0]

### Added

- `locator: true`, a small map of where the map lies; `scale: true`, a scale bar; `parallels: true`, the equator, the tropics and the polar circles; `north: true`, a north arrow.
- `shades`: a choropleth, each country's or region's value in its class's shade.
- `cities: (largest: 5)`: the map's countries' most populated cities.
- Maps for exercises: places marked by numbers or letters in place of their names (`labels: "numbers"`), or drawn without their name (`(name: "…", label: false)`).
- Shapes of one's own: a zone's or a line's GeoJSON (`shape: json("….geojson")`).
- A group's, a zone's, a route's or a flow's colour asked by its name (`colour: "blue"`).
- `print: "bw"`: groups and zones in black patterns, for a page printed in black and white.
- A past state whose borders are approximate drawn dashed, its legend saying so.
- Decolonisation year by year: nine past years more, from 1948 to 1976; France's borders from 1815 to 1925 and its colonial empire from 1900 to 1963.
- Alaska and Hawaii in insets under the United States.
- A manual for each package, attached to each release.
- A live demo on the site (Typst in the browser, a map drawn as one types, its parameters' help and completion), and a gallery of maps by region of the world.

### Changed

- **The map's parameters reviewed** before a first release: `legend` for what a group, a zone, a route or a flow says; `points` (a place, its name, its icon, its legend); `circles`; `labels` for every kind's names; a flow's end of several places; `icon-set`. Maps written for 0.21.0 need these names.
- The countries at 1:10m (finer coasts and borders, at the scale of the regions, lakes and rivers); a border two countries share drawn once.
- A name drawn with a halo, legible over a border, the region's colour kept around it.
- The countries as the UN recognises them (Crimea, Western Sahara, the Golan, East Jerusalem), and their capitals as Wikidata gives them.
- Names placed where they fit: a relief's, a river's or a sea's name that finds no room left out rather than laid over another; names across the 180th meridian on their larger part's side.
- Rivers drawn whole through their lakes and reservoirs (a reservoir drawn only from its year on a past map), more rivers named in the six languages, North America's and Australia's rivers, those that run only in the rains dashed.
- The packages much lighter: their data in CBOR, the past's outlines shared across years, a border two outlines share stored once (some 10 MB unpacked for both, from some 28).
- notosaurus-atlas-history under `MIT AND CC0-1.0` (OpenHistoricalMap's borders of a licence of their own credited: CC BY 4.0, CC BY-IGO): no more GPL-3.0 data.

### Fixed

- Corsica and Sardinia apart on every past map: a past state's coast is today's, not its waters.
- A past state's exclaves kept (Schwarzburg-Rudolstadt's Frankenhausen in 1815, Liechtenstein, Belgium's Baarle-Hertog), never left as land of no one.
- Shapes across the 180th meridian drawn in one piece.
- A country by the sea only when its own land has a coast; a past state by the sea is a sea route's place.
- A dominion no empire's after the year it left it.
- A city asked twice drawn once; `population()` and the map take the same city.
- "RU" is Russia; a lake found as a lesson writes it ("lac Tchad").
