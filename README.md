# notosaurus-atlas

[![notosaurus-atlas on Typst Universe](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fapi.github.com%2Frepos%2Ftypst%2Fpackages%2Fcontents%2Fpackages%2Fpreview%2Fnotosaurus-atlas&query=%24%5B-1%3A%5D.name&prefix=v&logo=typst&label=notosaurus-atlas&color=239DAD)](https://typst.app/universe/package/notosaurus-atlas)
[![Licences: MIT for the code, open licences for the data](https://img.shields.io/badge/licence-MIT%20%2B%20open%20data-blue)](#licences)

A ready-made school atlas for [Typst](https://typst.app): one function, `map()`, draws a
geographic map from names only. You never give an outline, a coordinate or a position: the
atlas has the places, the map frames them, colors them, places their names and draws its legend.

**[Try the live demo →](https://cchabanois.github.io/notosaurus-atlas/demo.html)** (Typst in your browser: edit a map and see it drawn)
· [Website](https://cchabanois.github.io/notosaurus-atlas/) · [Gallery](https://cchabanois.github.io/notosaurus-atlas/gallery.html)
· [Manual](https://cchabanois.github.io/notosaurus-atlas/manual.pdf) · [History manual](https://cchabanois.github.io/notosaurus-atlas/manual-history.pdf)

![France with eight cities, four rivers and its mountains](packages/notosaurus-atlas/examples/france.png)
![Europe in 1914: the two alliances](packages/notosaurus-atlas-history/examples/europe-1914.png)

It comes as two packages, built together from this repository at one version:

- [**notosaurus-atlas**](packages/notosaurus-atlas/README.md): today's world. Licence
  `MIT AND Unicode-3.0 AND CC0-1.0`.
- [**notosaurus-atlas-history**](packages/notosaurus-atlas-history/README.md): the same map with
  the borders of a past year, 1810 to 1991. Licence `MIT AND CC0-1.0 AND CC-BY-4.0 AND CC-BY-3.0-IGO`.

What the map draws:

- **Countries** by their usual name in French, English, German, Spanish, Italian or Portuguese,
  or their ISO code (`"Espagne"`, `"Spain"`, `"ESP"`, `"ES"`); their far parts in insets (France's
  overseas departments, Hawaii); small lands ringed so they show; a disputed land drawn as the
  United Nations recognise it (Crimea Ukraine's, Western Sahara, the Golan Syria's, East
  Jerusalem Palestine's).
- **Cities**: Natural Earth's populated places (some 7,400: capitals, the regions' capitals, the largest
  cities, towns such as Versailles or Inverness), the places of history lessons by today's or a
  former name (`"Constantinople"`, `"Lutèce"`, `"Leningrad"`, `"Aix-la-Chapelle"`, `"Verdun"`), and
  the sites lessons name that are no towns (`"Lascaux"`, `"Gorée"`, `"Roissy"`, `"Kourou"`).
- **Regions** (a country's first-level divisions, and nations such as Scotland), **rivers**,
  **reliefs** (mountains, deserts, plains, peninsulas, islands; peaks and volcanoes, a ▲ each;
  landforms with no outline, such as the Paris Basin, named at their place) and **waters** (oceans, seas,
  gulfs, straits, canals, lakes), each by its name in any of these languages (a lake with its
  word for lake too: `"lac Tchad"`, `"lago di Garda"`).
- **Groups** colored with a legend (alliances, blocs, a union's members), **zones** made of
  regions, **circles** (cities sized by a number, proportional circles).
- **Elevation** (`elevation: true`): the land in tints of its altitude, from the lowlands' green
  to the high mountains' browns, the glaciers and ice sheets white, a relief map as a school atlas
  draws it, its legend in the page's language; at every scale, from the world's to a region's
  (Brittany's moors, the Alps' valleys).
- **Sea and land routes** that find their way by sea (round Africa, or through Suez when it is
  named), **flows** as arrows as wide as their value.
- **Borders of a past year**, from 1810 to 1991 (Napoleon's Empire, the Congress of Vienna, the colonial empires,
  1914's alliances, the Cold War's blocs): notosaurus-atlas-history's map.
- **Polar views** (`pole: "north"` or `"south"`), a **frame** on a part of the world, a
  **locator** map, a **scale**, the **parallels** and a **grid** of latitudes and longitudes labelled
  in degrees (to read a place's coordinates); **points** (at a place or by coordinates,
  with an icon) and **lines** for what the atlas lacks; a page printed in black and white
  (`print: "bw"`).
- Places by their codes, the safe way (ISO 3166-1 and 3166-2, Wikidata items, `"Brest, FR"`),
  labels written in the document's language (`lang: auto`), icons of its own (Maki's).
- Labels placed apart, never cut by the frame; places too close to be told apart (Paris and La
  Défense on a map of France) enlarged in a **zoom inset**; a name the atlas lacks stops the map
  with the names it has nearest, never a guess.

It was made for [Notosaurus](https://github.com/cchabanois/notosaurus), which turns a lesson
into flashcards: its AI writes a figure's names, this atlas draws the map. It works in any
Typst document.

## Usage

Download the archives from the [releases](https://github.com/cchabanois/notosaurus-atlas/releases)
and unpack each as a local package (on Linux, `~/.local/share/typst/packages/preview/<name>/<version>/`
— the history package imports `@preview/notosaurus-atlas`, so both go under `preview`; see
[Typst's packages](https://github.com/typst/packages#local-packages) for other systems):

```typ
#import "@preview/notosaurus-atlas:0.32.0": map

#set page(width: auto, height: auto, margin: 6pt)
#map(countries: "France", cities: ("Paris", "Lyon", "Marseille"), rivers: ("Loire", "Seine"))
#map(routes: ((legend: "Vasco da Gama", places: ("Lisbonne", "cap de Bonne-Espérance", "Calicut"), by: "sea"),))
```

```typ
#import "@preview/notosaurus-atlas-history:0.32.0": map

#map(
  year: 1914,
  groups: (
    (legend: "Triple Entente", countries: ("France", "Royaume-Uni", "Russie")),
    (legend: "Triple Alliance", countries: ("Allemagne", "Autriche-Hongrie", "Italie")),
  ),
)
```

notosaurus-atlas is on Typst Universe (a release once Typst has accepted it): importing it is
enough. notosaurus-atlas-history is not yet: unpack its archive from a
[release](https://github.com/cchabanois/notosaurus-atlas/releases) as a local package (the
[manual](https://cchabanois.github.io/notosaurus-atlas/manual.pdf)'s Installing).

## Documentation

- [How a map is made](docs/how-it-works.md): from `#map(...)` to the map on the page, step by
  step (the data built once, then the map function: names found, frame, projection, shapes,
  names placed), each step with the function that does it.
- Each package's README: [notosaurus-atlas](packages/notosaurus-atlas/README.md) (every
  parameter in a table), [notosaurus-atlas-history](packages/notosaurus-atlas-history/README.md)
  (the years it has).
- The manuals (PDF), one per package, their style `docs/manual-style.typ`:
  [notosaurus-atlas's](https://cchabanois.github.io/notosaurus-atlas/manual.pdf) (`docs/manual.typ`):
  every parameter taught with a map drawn for each, the data, the refusals, performance,
  licences; [notosaurus-atlas-history's](https://cchabanois.github.io/notosaurus-atlas/manual-history.pdf)
  (`docs/manual-history.typ`): what the past adds, its years, states and empires, refusals, data
  and licence. Each release has them attached (one manual for both packages before, from 0.22.0).
- The [gallery](https://cchabanois.github.io/notosaurus-atlas/gallery.html): every example
  with its code, on the documentation site (GitHub Pages).
- The function's comments (`packages/notosaurus-atlas/internal.typ`, `one-map` and `map`), and
  Notosaurus's rule for its AI
  ([`typst_rules/map.md`](https://github.com/cchabanois/notosaurus/blob/main/core/notosaurus_core/typst_rules/map.md)),
  which says when to use each parameter.

## Contributing

How the repository is laid out, how the data is built, how the tests run and how a version is
released: [CONTRIBUTING.md](CONTRIBUTING.md).

## Licences

- The code (both packages' `lib.typ` and `internal.typ`, `plugin/`, `tools/`, `tests/`): MIT License ([LICENSE](LICENSE)).
  The geometry plugin built from `plugin/` holds Rust's standard library, dlmalloc, libm and unicode-segmentation, MIT too
  ([LICENSE-Rust](packages/notosaurus-atlas/LICENSE-Rust)).
  Versions up to 0.19.0 were released under the GNU Affero General Public License v3.0 or
  later; they stay so.
- The data, in the released archives:
  - [Natural Earth](https://www.naturalearthdata.com/): public domain.
  - [Unicode CLDR](https://cldr.unicode.org/) 46 (countries' usual names, in notosaurus-atlas):
    Unicode License v3 ([LICENSE-CLDR](packages/notosaurus-atlas/LICENSE-CLDR)).
  - [Maki](https://github.com/mapbox/maki) 8.0.1 by Mapbox (the map's icons, in notosaurus-atlas,
    `tools/icons.py`): CC0 1.0 ([LICENSE-Maki](packages/notosaurus-atlas/LICENSE-Maki)).
  - [ETOPO 2022](https://www.ncei.noaa.gov/products/etopo-global-relief-model) (the elevation's
    tints, in notosaurus-atlas, `tools/atlas_elevation.py`): CC0 1.0. NOAA National Centers for
    Environmental Information, 2022: ETOPO 2022 15 Arc-Second Global Relief Model.
    [doi:10.25921/fd45-gt74](https://doi.org/10.25921/fd45-gt74) (its 60 arc-second grid).
  - [Wikidata](https://www.wikidata.org/) (places of history, straits, peaks, volcanoes and
    landforms, names, rivers' names): CC0.
  - [OpenHistoricalMap](https://www.openhistoricalmap.org/) (past borders, in
    notosaurus-atlas-history): CC0, map data courtesy of the OpenHistoricalMap project, in the
    public domain unless otherwise noted; parts of some borders under CC BY 4.0 and CC BY-IGO,
    their sources' (OHM's `license` tags): each credited in the history package's `NOTICE`
    (`tools/atlas-ohm-licences.json`, the build stopping on a source it doesn't credit).
  - The states OpenHistoricalMap lacks (in notosaurus-atlas-history) are made of Natural Earth's
    countries and divisions (`tools/atlas-past-fills.json`), named by Wikidata.
    Versions of notosaurus-atlas-history up to 0.23.0's release candidates were under `MIT AND GPL-3.0-only`, their
    borders derived in part from André Ourednik's historical-basemaps (GPL-3.0); they stay so.

  Each package's `NOTICE` says which of its files comes from where.

  [![Made with Natural Earth](docs/natural-earth.png)](https://www.naturalearthdata.com/)

  Made with Natural Earth. Free vector and raster map data @ [naturalearthdata.com](https://www.naturalearthdata.com/). Natural Earth asks no credit; it is given as its
  [terms of use](https://www.naturalearthdata.com/about/terms-of-use/) suggest (its logo
  `docs/natural-earth.png`, on the manuals' title page too).
- `tests/fonts/DejaVuSans.ttf`: DejaVu fonts licence ([its text](tests/fonts/DejaVuSans-LICENSE.txt)).
