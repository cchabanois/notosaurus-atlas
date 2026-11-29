# notosaurus-atlas

A ready-made school atlas for [Typst](https://typst.app): one function, `map()`, draws a
geographic map from names only. You never give an outline, a coordinate or a position: the
atlas has the places, the map frames them, colours them, places their names and draws its legend.

- **Countries** by their usual name in French, English, German, Spanish, Italian or Portuguese,
  or their ISO code (`"Espagne"`, `"Spain"`, `"ESP"`); their far parts in insets (France's
  overseas departments, Hawaii); small lands ringed so they show.
- **Cities**: capitals, the largest cities, and the places of history lessons by today's or a
  former name (`"Constantinople"`, `"Lutèce"`, `"Leningrad"`, `"Aix-la-Chapelle"`, `"Verdun"`).
- **Regions** (a country's first-level divisions, and nations such as Scotland), **rivers**,
  **reliefs** (mountains, deserts, plains, peninsulas, islands) and **waters** (oceans, seas,
  gulfs, straits, canals, lakes), each by its name in any of these languages.
- **Groups** coloured with a legend (alliances, blocs, a union's members), **zones** made of
  regions, **choropleth-like values** (cities sized by a number, proportional circles).
- **Sea and land routes** that find their way by sea (round Africa, or through Suez when it is
  named), **flows** as arrows as wide as their value.
- **Borders of a past year**, from 1815 to 1991 (the Congress of Vienna, the colonial empires,
  1914's alliances, the Cold War's blocs).
- **Polar views** (`pole: "north"` or `"south"`), a **frame** on a part of the world, points,
  lines and icons by coordinates for what the atlas lacks.
- Labels placed apart, never cut by the frame; a name the atlas lacks stops the map with the
  names it has nearest, never a guess.

It was made for [Notosaurus](https://github.com/cchabanois/notosaurus), which turns a lesson
into flashcards: its AI writes a figure's names, this atlas draws the map. It works in any
Typst document.

## Usage

Download `notosaurus-atlas-<version>.tar.gz` from the
[releases](https://github.com/cchabanois/notosaurus-atlas/releases) and unpack it as a local
package (on Linux, `~/.local/share/typst/packages/local/notosaurus-atlas/<version>/`; see
[Typst's packages](https://github.com/typst/packages#local-packages) for other systems):

```typ
#import "@local/notosaurus-atlas:0.19.0": map

#set page(width: auto, height: auto, margin: 6pt)
#map(countries: ("France",), cities: ("Paris", "Lyon", "Marseille"), rivers: ("Loire", "Seine"))

#map(
  year: 1914,
  groups: (
    (name: "Triple Entente", countries: ("France", "Royaume-Uni", "Russie")),
    (name: "Triple Alliance", countries: ("Allemagne", "Autriche-Hongrie", "Italie")),
  ),
)

#map(routes: ((name: "Vasco da Gama", places: ("Lisbonne", "cap de Bonne-Espérance", "Calicut"), by: "sea"),))
```

Notosaurus unpacks it as `preview/notosaurus-atlas/<version>/` in a folder given to Typst as
its package path, and imports `@preview/notosaurus-atlas:<version>`. The package is not on
Typst Universe.

The function's parameters are described in its comments (`lib.typ`, `one-map` and `map`);
Notosaurus's rule for its AI
([`typst_rules/map.md`](https://github.com/cchabanois/notosaurus/blob/main/core/notosaurus_core/typst_rules/map.md))
says when to use each.

## Layout

- `lib.typ`: the `map` function, the package's entrypoint.
- `typst.toml`: the package's manifest, shipped as it is: its `version` is the only place to
  change the atlas's version.
- `tools/atlas.py`: builds the data and writes `dist/notosaurus-atlas-<version>.tar.gz`
  (its docstring: every source, every step); `tools/atlas_cache.py` keeps its steps.
- `tools/atlas-*.json`: what Wikidata gave (places of history, straits, regions', nations' and
  past states' names), committed so that the same atlas is built whatever day it is made.
- `NOTICE`, `LICENSE-CLDR`, `LICENSE-historical-basemaps`: shipped in the archive with the data.
- `tests/`: the build tool's cache, and the map function on a built archive's data.

## Building

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/atlas.py [sources folder] [--refresh-history] [--cache=<dir> | --no-cache]
```

The sources are downloaded unless the folder given has them: Natural Earth 5.1.2, Unicode
CLDR 46, OpenHistoricalMap (through Overpass: some 150 MB a year of borders), historical-basemaps.
Each step's result is kept in `~/.cache/notosaurus-atlas`, so a build redoes only what changed
and writes the archive a whole build would, byte for byte. A whole build takes some 12 minutes;
`lib.typ` alone changed, a few seconds. Wikidata is asked only with `--refresh-history`.

## Tests

```sh
gh release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist  # or build it
.venv/bin/pytest -n auto
```

The tests draw maps with the checkout's `lib.typ` on the data of `dist/`'s archive (typst.toml's
version if built, else the newest; `ATLAS_ARCHIVE=<file>` another), as Notosaurus draws them.
CI does the same with the latest release's archive.

## Releasing

A full build needs the network for long (Overpass) and some 12 minutes, so releases are made
locally, not in CI: raise `version` in `typst.toml`, commit, then

```sh
tools/release.sh [sources folder]
```

builds the archive, runs the tests on it, tags `v<version>` and creates the GitHub release with
the archive attached (its sha256 in the notes). Notosaurus then takes it with its
`tools/atlas_fetch.py <version>`. Never rebuild a released version under the same name:
Notosaurus unpacks archives once, into a cache named after them.

## Licences

- The code (`lib.typ`, `tools/`, `tests/`): GNU Affero General Public License v3.0 or later
  ([LICENSE](LICENSE)).
- The data, in the released archive:
  - [Natural Earth](https://www.naturalearthdata.com/): public domain.
  - [Unicode CLDR](https://cldr.unicode.org/) 46 (countries' usual names): Unicode License v3
    ([LICENSE-CLDR](LICENSE-CLDR)).
  - [Wikidata](https://www.wikidata.org/) (places of history, straits, names): CC0.
  - [OpenHistoricalMap](https://www.openhistoricalmap.org/) (past borders): CC0.
  - [historical-basemaps](https://github.com/aourednik/historical-basemaps) by André Ourednik
    (the land OpenHistoricalMap leaves to no state): GPL-3.0
    ([LICENSE-historical-basemaps](LICENSE-historical-basemaps)).

  [NOTICE](NOTICE) says which data comes from where.
- `tests/fonts/DejaVuSans.ttf`: DejaVu fonts licence ([its text](tests/fonts/DejaVuSans-LICENSE.txt)).
