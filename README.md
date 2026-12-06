# notosaurus-atlas

A ready-made school atlas for [Typst](https://typst.app): one function, `map()`, draws a
geographic map from names only. You never give an outline, a coordinate or a position: the
atlas has the places, the map frames them, colours them, places their names and draws its legend.

**[Try the live demo →](https://cchabanois.github.io/notosaurus-atlas/demo.html)** (Typst in your browser: edit a map and see it drawn)
· [Website](https://cchabanois.github.io/notosaurus-atlas/) · [Gallery](https://cchabanois.github.io/notosaurus-atlas/gallery.html)
· [Manual](https://cchabanois.github.io/notosaurus-atlas/manual.pdf) · [History manual](https://cchabanois.github.io/notosaurus-atlas/manual-history.pdf)

![France with eight cities, four rivers and its mountains](packages/notosaurus-atlas/examples/france.png)
![Europe in 1914: the two alliances](packages/notosaurus-atlas-history/examples/europe-1914.png)

It comes as two packages, built together from this repository at one version:

- [**notosaurus-atlas**](packages/notosaurus-atlas/README.md): today's world. Licence
  `MIT AND Unicode-3.0 AND CC0-1.0`.
- [**notosaurus-atlas-history**](packages/notosaurus-atlas-history/README.md): the same map with
  the borders of a past year, 1815 to 1991. Licence `MIT AND CC0-1.0 AND CC-BY-4.0 AND CC-BY-3.0-IGO`.

What the map draws:

- **Countries** by their usual name in French, English, German, Spanish, Italian or Portuguese,
  or their ISO code (`"Espagne"`, `"Spain"`, `"ESP"`, `"ES"`); their far parts in insets (France's
  overseas departments, Hawaii); small lands ringed so they show; a disputed land drawn as the
  United Nations recognise it (Crimea Ukraine's, Western Sahara, the Golan Syria's, East
  Jerusalem Palestine's).
- **Cities**: capitals, the regions' capitals, the largest cities, and the places of history lessons by today's or a
  former name (`"Constantinople"`, `"Lutèce"`, `"Leningrad"`, `"Aix-la-Chapelle"`, `"Verdun"`).
- **Regions** (a country's first-level divisions, and nations such as Scotland), **rivers**,
  **reliefs** (mountains, deserts, plains, peninsulas, islands) and **waters** (oceans, seas,
  gulfs, straits, canals, lakes), each by its name in any of these languages (a lake with its
  word for lake too: `"lac Tchad"`, `"lago di Garda"`).
- **Groups** coloured with a legend (alliances, blocs, a union's members), **zones** made of
  regions, **circles** (cities sized by a number, proportional circles).
- **Sea and land routes** that find their way by sea (round Africa, or through Suez when it is
  named), **flows** as arrows as wide as their value.
- **Borders of a past year**, from 1815 to 1991 (the Congress of Vienna, the colonial empires,
  1914's alliances, the Cold War's blocs): notosaurus-atlas-history's map.
- **Polar views** (`pole: "north"` or `"south"`), a **frame** on a part of the world, a
  **locator** map, a **scale** and the **parallels**; **points** (at a place or by coordinates,
  with an icon) and **lines** for what the atlas lacks; a page printed in black and white
  (`print: "bw"`).
- Places by their codes, the safe way (ISO 3166-1 and 3166-2, Wikidata items, `"Brest, FR"`),
  labels written in the document's language (`lang: auto`), icons of its own (Maki's).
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
#import "@preview/notosaurus-atlas:0.24.0": map

#set page(width: auto, height: auto, margin: 6pt)
#map(countries: "France", cities: ("Paris", "Lyon", "Marseille"), rivers: ("Loire", "Seine"))
#map(routes: ((legend: "Vasco da Gama", places: ("Lisbonne", "cap de Bonne-Espérance", "Calicut"), by: "sea"),))
```

```typ
#import "@preview/notosaurus-atlas-history:0.24.0": map

#map(
  year: 1914,
  groups: (
    (legend: "Triple Entente", countries: ("France", "Royaume-Uni", "Russie")),
    (legend: "Triple Alliance", countries: ("Allemagne", "Autriche-Hongrie", "Italie")),
  ),
)
```

The packages are not on Typst Universe yet.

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

## Layout

- `packages/notosaurus-atlas/`: the present's own files, shipped as they are: `lib.typ` (its entrypoint:
  it exports `map`, `population`, `atlas-icon` and `map-icons` only), `internal.typ` (`one-map` and `map`) and the files it imports (`data.typ` … `around.typ`: the rest, `docs/how-it-works.md` says which holds what), `typst.toml`, `NOTICE` (which file is under what),
  `LICENSE-CLDR`, `LICENSE-Maki`, `icons.json` (the icons, `tools/icons.py`), `README.md`; `examples/` (the README's examples and their images, never
  shipped: `exclude` in `typst.toml`).
- `packages/notosaurus-atlas-history/`: the past's: `lib.typ` (its entrypoint, the same
  exports), `internal.typ` (the present's `map` given the borders of then, its `borders`), `typst.toml`, `NOTICE`, `LICENSE-CC-BY-4.0`,
  `LICENSE-CC-BY-3.0-IGO`, `README.md`, `examples/`.
- Both typst.toml at one version, the history's `internal.typ` importing the present's at it
  (tools/atlas.py checks it).
- `tools/atlas.py`: builds the data and writes `dist/notosaurus-atlas-<version>.tar.gz` and
  `dist/notosaurus-atlas-history-<version>.tar.gz` (its docstring and its constants' comments: every source, every step);
  the code its steps run in `tools/atlas_*.py`, by concern (its docstring says which holds what);
  `tools/atlas_cache.py` keeps its steps.
- `tools/atlas-*.json`: what Wikidata gave (places of history, straits, regions', nations', rivers' and
  past states' names, reservoirs' years), and the lists kept by hand (`atlas-past-fills.json`,
  `atlas-ohm-licences.json`), committed so that the same atlas is built whatever day it is made.
- `tools/docs.py`: the examples' images (`images`), each package's manual (`manual`,
  from `docs/manual.typ` and `docs/manual-history.typ`) and the documentation site (`site`), its style `docs/style.css`; `.github/workflows/pages.yml` builds the site and deploys it to
  GitHub Pages from main.
- `tests/`: the build tool's cache, each package's map on built archives' data, the examples
  (`test_docs.py`).

## Building

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/atlas.py [sources folder] [--refresh-history] [--cache=<dir> | --no-cache] [--no-sources-cache] [--present-only]
```

`--present-only` builds notosaurus-atlas alone, without the past's states (each year's, the
build's longest steps) nor the history package: a minute, not twelve. To try a change of today's
data; a release builds both.

The sources are Natural Earth 5.1.2 (its world rivers and its European, North American and Australian ones), Unicode CLDR 46, OpenHistoricalMap (through Overpass: some
150 MB a year of borders). Each is downloaded once per machine and kept in
`$XDG_CACHE_HOME/notosaurus-atlas-sources` (else `~/.cache/notosaurus-atlas-sources`), under a
key of what pins it (its URL at a fixed version or commit, the Overpass query at a fixed date):
a pin raised downloads it anew. A folder given keeps them instead, each by its name;
`--no-sources-cache` keeps none. A source the machine doesn't keep is taken from the release
[`sources`](https://github.com/cchabanois/notosaurus-atlas/releases/tag/sources) before its
server is asked: one archive or more per source and pin, each publish adding one for the files the
release lacked (`natural-earth-5.1.2-<hash>…`, `ohm-2026-11-01-<hash>…`), `index.json` each file's
archive and sha256, a file unlike it refused. With `ATLAS_SOURCES_RELEASE_ONLY=1` (the CI's
workflows), every source comes from the release alone, never its server: one it lacks stops the
build, even kept on the machine. A new source (a pin raised, a file added) is published first:
build it here, then `python tools/atlas_sources.py publish`. So the atlas is made again
any day, on any machine, without OpenHistoricalMap's Overpass. `python tools/atlas_sources.py
publish` adds what a build read (`dist/sources.json`) and the release lacks, in new archives,
never replacing one; `tools/release.sh` runs it before each release. Downloads are written aside then renamed, so a build stopped
midway leaves no half file; a download that fails is asked again a few times, and an Overpass
answer cut short (its `remark`) is refused, never kept. `tools/release.sh` builds with the
machine's folder too: it checks that the archives' own files are the checkout's
(`tools/release_check.py`), makes a draft release at the commit origin has, downloads its
assets back to compare their sha256, and only then publishes it (the tag made then);
`--rc <n>` makes a pre-release, `--dry-run` says what it would tell GitHub.
Each step's result is kept in `$XDG_CACHE_HOME/notosaurus-atlas` (else `~/.cache/notosaurus-atlas`;
`--cache=<dir>` another, `--no-cache` none), so a build redoes only what changed
and writes the archives a whole build would, byte for byte. A whole build takes some 12 minutes;
a `lib.typ` alone changed, a few seconds. Wikidata is asked only for what `tools/atlas-*.json`
lacks (a region, a river, a state, a place added), all of it again with `--refresh-history`.

## Tests

```sh
gh release download --repo cchabanois/notosaurus-atlas --pattern '*.tar.gz' --dir dist  # or build them
npm ci --prefix tools/demo  # the live demo's test reads the archive with cborg
.venv/bin/pytest -n auto
```

The tests draw maps with the checkout's packages on the data of `dist/`'s archives (the
packages' version if built, else the newest; `ATLAS_DIST=<folder>` another), as Notosaurus draws
them. CI builds that data itself (`tools/atlas.py`, both packages) from the release `sources`
alone (`ATLAS_SOURCES_RELEASE_ONLY=1`: a source it lacks stops the build), its steps kept between runs: a change of the data is tried in its own pull request, no
pre-release first. The site builds it the same way, its gallery (`docs/gallery/<region>/`, maps of
its own besides the packages' examples) drawn on it.

The examples (`packages/<name>/examples/*.typ`) are drawn by the tests too, each against the
image beside it: after a change to an example or to a `lib.typ` that changes how it draws, make
the images again and commit them.

```sh
.venv/bin/python tools/docs.py images           # each example's PNG beside it
.venv/bin/python tools/docs.py manual notosaurus-atlas manual.pdf  # a package's manual
.venv/bin/python tools/docs.py site _site       # the documentation site, as Pages serves it
```

## Releasing

Releases are made by CI. After every merge on `main`, `.github/workflows/draft-release.yml` keeps a
draft GitHub release ready for the packages' version: both archives built from `main` (from the
release `sources`, no server asked), checked to hold the commit's own files, tested, the manuals
compiled, the four attached with their sha256 in the notes, downloaded back and compared
(`tools/release.sh --draft`). The notes begin with the version's section of
[CHANGELOG.md](CHANGELOG.md), kept by hand: write it before the release (`tools/changelog_section.py`;
no section, no draft, and `tests/test_changelog.py` fails). To release: raise `version` in both
`typst.toml` (and the version the history's `internal.typ` imports, the examples', the manuals' and
the READMEs' imports) in a pull request, with its changelog section; once it is merged and the draft
made, publish the draft on GitHub, which tags `v<version>` at that commit. Once a version is published, nothing is drafted until it is raised.

The same by hand, from a clean checkout as origin has it, gh signed in (`--rc <n>`: a
pre-release of a branch, `v<version>-rc.<n>`, published at once: rare, pull requests building
their own data; Notosaurus tries an atlas unreleased with `NOTOSAURUS_ATLAS_DIR`):

```sh
tools/release.sh [--rc <n> | --draft] [--dry-run] [sources folder] [--refresh-history]
tools/release.sh [--rc <n> | --draft] [--dry-run] --upload <folder>  # archives built already
```

When new data changes how an example draws, the pull request's tests say its image is outdated:
build (`tools/atlas.py`), make the images (`tools/docs.py images`), commit them. Notosaurus then
pins a release with its `tools/atlas_fetch.py <version>`. Never rebuild a released version under
the same name: Notosaurus unpacks archives once, into a cache named after them.

## Licences

- The code (both packages' `lib.typ` and `internal.typ`, `tools/`, `tests/`): MIT License ([LICENSE](LICENSE)).
  Versions up to 0.19.0 were released under the GNU Affero General Public License v3.0 or
  later; they stay so.
- The data, in the released archives:
  - [Natural Earth](https://www.naturalearthdata.com/): public domain.
  - [Unicode CLDR](https://cldr.unicode.org/) 46 (countries' usual names, in notosaurus-atlas):
    Unicode License v3 ([LICENSE-CLDR](packages/notosaurus-atlas/LICENSE-CLDR)).
  - [Maki](https://github.com/mapbox/maki) 8.0.1 by Mapbox (the map's icons, in notosaurus-atlas,
    `tools/icons.py`): CC0 1.0 ([LICENSE-Maki](packages/notosaurus-atlas/LICENSE-Maki)).
  - [Wikidata](https://www.wikidata.org/) (places of history, straits, names, rivers' names): CC0.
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
