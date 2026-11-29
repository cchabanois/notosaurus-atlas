# notosaurus-atlas

A ready-made school atlas for [Typst](https://typst.app): one function, `map()`, draws a
geographic map from names only. You never give an outline, a coordinate or a position: the
atlas has the places, the map frames them, colours them, places their names and draws its legend.

It comes as two packages, built together from this repository at one version:

- [**notosaurus-atlas**](packages/notosaurus-atlas/README.md): today's world. Licence
  `MIT AND Unicode-3.0`.
- [**notosaurus-atlas-history**](packages/notosaurus-atlas-history/README.md): the same map with
  the borders of a past year, 1815 to 1991. Licence `MIT AND GPL-3.0-only` (its borders are
  derived from GPL-3.0 data).

What the map draws:

- **Countries** by their usual name in French, English, German, Spanish, Italian or Portuguese,
  or their ISO code (`"Espagne"`, `"Spain"`, `"ESP"`); their far parts in insets (France's
  overseas departments, Hawaii); small lands ringed so they show.
- **Cities**: capitals, the largest cities, and the places of history lessons by today's or a
  former name (`"Constantinople"`, `"Lutèce"`, `"Leningrad"`, `"Aix-la-Chapelle"`, `"Verdun"`).
- **Regions** (a country's first-level divisions, and nations such as Scotland), **rivers**,
  **reliefs** (mountains, deserts, plains, peninsulas, islands) and **waters** (oceans, seas,
  gulfs, straits, canals, lakes), each by its name in any of these languages.
- **Groups** coloured with a legend (alliances, blocs, a union's members), **zones** made of
  regions, **values** (cities sized by a number, proportional circles).
- **Sea and land routes** that find their way by sea (round Africa, or through Suez when it is
  named), **flows** as arrows as wide as their value.
- **Borders of a past year**, from 1815 to 1991 (the Congress of Vienna, the colonial empires,
  1914's alliances, the Cold War's blocs): notosaurus-atlas-history's map.
- **Polar views** (`pole: "north"` or `"south"`), a **frame** on a part of the world, points,
  lines and icons by coordinates for what the atlas lacks.
- Labels placed apart, never cut by the frame; a name the atlas lacks stops the map with the
  names it has nearest, never a guess.

It was made for [Notosaurus](https://github.com/cchabanois/notosaurus), which turns a lesson
into flashcards: its AI writes a figure's names, this atlas draws the map. It works in any
Typst document.

## Usage

Download the archives from the [releases](https://github.com/cchabanois/notosaurus-atlas/releases)
and unpack each as a local package (on Linux, `~/.local/share/typst/packages/preview/<name>/<version>/`
— the history package imports `@preview/notosaurus-atlas`, so both go under `preview`; see
[Typst's packages](https://github.com/typst/packages#local-packages) for other systems):

```typ
#import "@preview/notosaurus-atlas:0.20.0": map

#set page(width: auto, height: auto, margin: 6pt)
#map(countries: ("France",), cities: ("Paris", "Lyon", "Marseille"), rivers: ("Loire", "Seine"))
#map(routes: ((name: "Vasco da Gama", places: ("Lisbonne", "cap de Bonne-Espérance", "Calicut"), by: "sea"),))
```

```typ
#import "@preview/notosaurus-atlas-history:0.20.0": map

#map(
  year: 1914,
  groups: (
    (name: "Triple Entente", countries: ("France", "Royaume-Uni", "Russie")),
    (name: "Triple Alliance", countries: ("Allemagne", "Autriche-Hongrie", "Italie")),
  ),
)
```

The packages are not on Typst Universe yet. The function's parameters are described in its
comments (`packages/notosaurus-atlas/lib.typ`, `one-map` and `map`); Notosaurus's rule for its AI
([`typst_rules/map.md`](https://github.com/cchabanois/notosaurus/blob/main/core/notosaurus_core/typst_rules/map.md))
says when to use each.

## Layout

- `packages/notosaurus-atlas/`: the present's own files, shipped as they are: `lib.typ` (the
  `map` function, its entrypoint), `typst.toml`, `NOTICE` (which file is under what),
  `LICENSE-CLDR`, `README.md`.
- `packages/notosaurus-atlas-history/`: the past's: `lib.typ` (the present's `map` given the
  borders of then, its `borders`), `typst.toml`, `NOTICE`, `LICENSE-historical-basemaps`, `README.md`.
- Both typst.toml at one version, the history's `lib.typ` importing the present's at it
  (tools/atlas.py checks it).
- `tools/atlas.py`: builds the data and writes `dist/notosaurus-atlas-<version>.tar.gz` and
  `dist/notosaurus-atlas-history-<version>.tar.gz` (its docstring: every source, every step);
  `tools/atlas_cache.py` keeps its steps.
- `tools/atlas-*.json`: what Wikidata gave (places of history, straits, regions', nations' and
  past states' names), committed so that the same atlas is built whatever day it is made.
- `tests/`: the build tool's cache, each package's map on built archives' data.

## Building

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/atlas.py [sources folder] [--refresh-history] [--cache=<dir> | --no-cache]
```

The sources are downloaded unless the folder given has them: Natural Earth 5.1.2, Unicode
CLDR 46, OpenHistoricalMap (through Overpass: some 150 MB a year of borders), historical-basemaps.
Each step's result is kept in `~/.cache/notosaurus-atlas`, so a build redoes only what changed
and writes the archives a whole build would, byte for byte. A whole build takes some 12 minutes;
a `lib.typ` alone changed, a few seconds. Wikidata is asked only with `--refresh-history`.

## Tests

```sh
gh release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist  # or build them
.venv/bin/pytest -n auto
```

The tests draw maps with the checkout's packages on the data of `dist/`'s archives (the
packages' version if built, else the newest; `ATLAS_DIST=<folder>` another), as Notosaurus draws
them. CI does the same with the latest release's archives.

## Releasing

A full build needs the network for long (Overpass) and some 12 minutes, so releases are made
locally, not in CI: raise `version` in both `typst.toml` (and the version the history's `lib.typ`
imports), commit, then

```sh
tools/release.sh [sources folder]
```

builds both archives, runs the tests on them, tags `v<version>` and creates the GitHub release
with both attached (their sha256 in the notes). Notosaurus then pins them with its
`tools/atlas_fetch.py <version>`. Never rebuild a released version under the same name:
Notosaurus unpacks archives once, into a cache named after them.

## Licences

- The code (both packages' `lib.typ`, `tools/`, `tests/`): MIT License ([LICENSE](LICENSE)).
  Versions up to 0.19.0 were released under the GNU Affero General Public License v3.0 or
  later; they stay so.
- The data, in the released archives:
  - [Natural Earth](https://www.naturalearthdata.com/): public domain.
  - [Unicode CLDR](https://cldr.unicode.org/) 46 (countries' usual names, in notosaurus-atlas):
    Unicode License v3 ([LICENSE-CLDR](packages/notosaurus-atlas/LICENSE-CLDR)).
  - [Wikidata](https://www.wikidata.org/) (places of history, straits, names): CC0.
  - [OpenHistoricalMap](https://www.openhistoricalmap.org/) (past borders, in
    notosaurus-atlas-history): CC0.
  - [historical-basemaps](https://github.com/aourednik/historical-basemaps) by André Ourednik
    (the land OpenHistoricalMap leaves to no state, in notosaurus-atlas-history): GPL-3.0
    ([LICENSE-historical-basemaps](packages/notosaurus-atlas-history/LICENSE-historical-basemaps)).
    notosaurus-atlas-history's borders are derived from it, so they are GPL-3.0 too, and a map
    drawn of a past year reproduces them.

  Each package's `NOTICE` says which of its files comes from where.
- `tests/fonts/DejaVuSans.ttf`: DejaVu fonts licence ([its text](tests/fonts/DejaVuSans-LICENSE.txt)).
