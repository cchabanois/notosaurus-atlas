# Changelog

All notable changes to notosaurus-atlas and notosaurus-atlas-history (one version for both). The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Updated by hand before
each release: a release's notes on GitHub are its section here (`tools/changelog_section.py`).
Versions up to 0.21.0: their release notes on GitHub.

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
