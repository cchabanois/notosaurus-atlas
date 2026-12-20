# Contributing to notosaurus-atlas

How the repository is laid out, how the data is built, how the tests run and how a version is
released. What the packages do and how to use them: [README.md](README.md); how a map is made,
step by step: [docs/how-it-works.md](docs/how-it-works.md).

A change goes through a pull request on `main`; the `tests` check (CI's build of the data and the
whole suite) must pass before it is merged.

## Layout

- `packages/notosaurus-atlas/`: the present's own files, shipped as they are: `lib.typ` (its entrypoint:
  it exports `map`, `population`, `atlas-icon` and `map-icons` only), `internal.typ` (`one-map` and `map`) and the files it imports (`plugin.typ` … `around.typ`: the rest, `docs/how-it-works.md` says which holds what), `typst.toml`, `NOTICE` (which file is under what),
  `LICENSE-CLDR`, `LICENSE-Maki`, `icons.json` (the icons, `tools/icons.py`), `README.md`; `examples/` (the README's examples and their images, never
  shipped: `exclude` in `typst.toml`).
- `packages/notosaurus-atlas-history/`: the past's: `lib.typ` (its entrypoint, the same
  exports), `internal.typ` (the present's `map` given the borders of then, its `borders`), `typst.toml`, `NOTICE`, `LICENSE-CC-BY-4.0`,
  `LICENSE-CC-BY-3.0-IGO`, `README.md`, `examples/`.
- Both typst.toml at one version, the history's `internal.typ` importing the present's at it
  (tools/atlas.py checks it).
- `plugin/`: the present's geometry plugin, in Rust, built to `packages/notosaurus-atlas/geometry.wasm`
  (committed and shipped, with `LICENSE-Rust`): [The geometry plugin](#the-geometry-plugin).
- `tools/atlas.py`: builds the data and writes `dist/notosaurus-atlas-<version>.tar.gz` and
  `dist/notosaurus-atlas-history-<version>.tar.gz` (its docstring and its constants' comments: every source, every step);
  the code its steps run in `tools/atlas_*.py`, by concern (its docstring says which holds what);
  `tools/atlas_cache.py` keeps its steps.
- `tools/atlas-*.json`: what Wikidata gave (places of history, straits, regions', nations', rivers' and
  past states' names, reservoirs' years, peaks' names and volcanoes, the peaks and landforms at a point), and the lists kept by hand (`atlas-past-fills.json`,
  `atlas-ohm-licences.json`), committed so that the same atlas is built whatever day it is made.
- `tools/docs.py`: the examples' images (`images`), each package's manual (`manual`,
  from `docs/manual.typ` and `docs/manual-history.typ`) and the documentation site (`site`), its style `docs/style.css`; `.github/workflows/pages.yml` builds the site and deploys it to
  GitHub Pages from main.
- `tools/docs_geojson.py`: the manual's GeoJSON files of one's own (`docs/*.geojson`: France's national
  parks, Brittany's intercommunalities' density, the oppida), fetched from open data and simplified; run again to refresh them.
- `tests/`: the build tool's cache, each package's map on built archives' data, the examples
  (`test_docs.py`).

## Building

```sh
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/atlas.py [sources folder] [--refresh-history] [--cache=<dir> | --no-cache] [--no-sources-cache] [--present-only]
```

`--present-only` builds notosaurus-atlas alone, without the past's states (each year's, the
build's longest steps) nor the history package: some 4 minutes from an empty cache, not 25. To try a change of today's
data; a release builds both.

The sources are Natural Earth 5.1.2 (its world rivers and its European, North American and Australian ones), Unicode CLDR 46, OpenHistoricalMap (through Overpass: some
150 MB a year of borders), NOAA's ETOPO 2022 relief model (its 60″ surface GeoTIFF, some
470 MB, pinned by its sha256 as well, `tools/atlas_elevation.py`: the elevation's tints, read with
rasterio, whose wheels hold GDAL; its three levels made side by side, some two minutes and a
gigabyte or two each, and beside them the fine level's tiles, a band of 30° of longitude at a
time, 13 bands of some 5 to 35 seconds and 250 MB each: some 45 seconds on 8 cores). Each is downloaded once per machine and kept in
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
and writes the archives a whole build would, byte for byte. A step is keyed by its code, its
parameters and what the steps it reads made (each result's sha256, kept beside it as
`<key>.sha256`), not by their keys: a step whose code changed but whose result did not (a helper
rewritten, a refactoring) is made again alone, the steps after it kept. A cache kept before these
records reads its results back once, recorded then; the steps reading another step are made again
once, their keys new. A whole build takes some 25 minutes from an empty cache (on 8 cores; the
past's years most of it, then the sea ways); nothing changed, or a `lib.typ` alone, some 10
seconds. Wikidata is asked only for what `tools/atlas-*.json`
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

## The geometry plugin

Typst interprets slowly, and a map's geometry is pure computation: it runs in a WebAssembly
plugin (`plugin/src/`, Rust, built to `packages/notosaurus-atlas/geometry.wasm`), a call a layer,
never a point (a call costs some 0.1 ms). Everything else stays in Typst: the options and their
refusals, what is shown and framed (`pick-projection`, `fitted`; the inverse `unflat` for the
frame's fitting, the locator and the scale, the plugin keeping its own copy for a name's spots),
`measure` and the labels' placement, the equirectangular page's points (`px`, `py`, `seen-x`: no
projection), a route's pieces across the meridian (`seam-pieces`).

Its answers are byte for byte those of the Typst they replaced: f64 in the same order, Typst's own
`libm` (the version Typst's `Cargo.lock` has: `calc.sin`, `cos`, `asin`), its `powi` and `round`
(`calc.rs`), lengths raw as Typst keeps them (a point is 127 of them: `RAW` in `plugin.typ`, `PT`
in `lib.rs`). A change keeps them so: the maps' SVG the same before and after ([Tests](#its-tests)).

### Its calls

`plugin.typ` alone loads it (`geometry-plugin`) and calls it, a Typst function a call: each encodes
what it is given (`cbor.encode`), answers at once when given nothing, and reads the answer back,
with `eval` (Typst code; its lengths `v*r`, `r` being `RAW`), `cbor`, or `array` (a byte an item,
1 on land). A ring or a line is sent as its points or by delta, as the atlas's files store it
(`cbor.rs`'s `points`); Typst reads a ring's points itself only where it needs them (`data.typ`'s
`points-of`). An item's keys are read in the Rust file that uses them.

| Call | `plugin.typ` | Called by | Config | Items | Answer | Rust |
|---|---|---|---|---|---|---|
| `rings` | `plugin-rings` | `map-clip`'s `rings`, `ring-parts` | clip | `p`, `b`, `g`, `l` | `eval`, `r` | `rings.rs` |
| `lines` | `plugin-lines` | `map-clip`'s `lines-of` | clip | `kind` (`"runs"`, `"cut"`, `"flat"`), `l` | `eval`, `r` | `lines.rs` |
| `ways` | `plugin-ways` | `map-clip`'s `ways-of` | clip | `p`, `shift` | `eval`, `r` | `lines.rs` |
| `shapes` | `plugin-shapes` | `map-clip`'s `shape-paths` | clip | `b`, `r` | `eval`, `r` | `shapes.rs` |
| `places` | `plugin-places` | `map-page`'s `places-of`, `river-places` | clip | `at` or `l` | `eval`, `r` | `page.rs` |
| `spots_on_land` | `plugin-spots-on-land` | `map-page`'s `spots-on-land` | clip | the land's rings; `w`, `h`, `at` | bytes | `land.rs` |
| `paged` | `plugin-paged` | `map-page`'s `shape-pages`, `map-projection`'s `plane-pages` | page | `p`, `densify` | `eval`, `r` | `page.rs` |
| `inside` | `plugin-inside` | `map-projection`'s `insides` | page | points | `eval` | `page.rs` |
| `project` | `plugin-project` | `map-projection`'s `flats` | projection | points | `cbor` | `projection.rs` |
| `on_land` | `plugin-on-land` | `geometry.typ`'s `within-rings` | none | rings; points | bytes | `land.rs` |
| `sizes` | `plugin-sizes` | `draw.typ`'s `largest-first` | none | rings | `eval` | `rings.rs` |
| `arced` | `plugin-arced` | `data.typ`'s `arced` | none | arcs; each place's rings of arcs (`~i`) | `cbor` | `arcs.rs` |
| `nearest` | `plugin-nearest` | `names.typ`'s `nearest-names` | none | the key (UTF-8); places' keys | `eval` | `names.rs` |

(`map-clip`, `map-page`, `map-projection`: `frame.typ`'s. The calls themselves: `lib.rs`.)

### Its config

A map's settings, in three levels, each built by `plugin.typ` alone, encoded once and given to a
call as `config:` (`plugin-rings.with(config: …)`):

| Builder (`plugin.typ`) | Made by | Keys | Read by |
|---|---|---|---|
| `projection-config` | `map-projection` | `name`, `sign`, `s`, `plane-of`'s constants (`rad`, `deg`, `big`, `n`, `c`, `r0`, `middle`, `lon0`, `sin1`, `cos1`, `a1`…`a4`, `mm`) | `project` |
| `page-config` | `map-projection` | the projection's, and `x-scale`, `x0`, `y0`, `unit`, `left`, `right`, `bottom`, `top`, `cx`, `cy`, `w`, `h`, `spans` | `paged`, `inside` |
| `clip-config` | `map-clip` | the page's, and `step`, `fx0`, `fx1`, `fy0`, `fy1`, `full`, `edge`, `world-edge`, `before-cell`, `antipode`, `curved`, `pole` | the others |

`map.rs` reads them (`Projection`, `Page`, `Clip`), each level whole (`cbor.rs`'s `Settings`): a
missing or unknown key is an error, named (`config: clip: no step`, `config: page: unknown key
k`). A key added goes in both, the builder and its reader.

### Its files

- `lib.rs`: the calls, each reading its arguments, calling its module, writing its answer.
- `map.rs`: the config's levels; a point on the page and back, a point or a box against the frame.
- `cbor.rs`: what Typst sends (CBOR as `cbor.encode` writes it, a ring's points or deltas, `Settings`).
- `answer.rs`: the answer, Typst code written as it is worked out, its numbers checked finite.
- `calc.rs`: Typst's own arithmetic (`calc.pow`, `round`, `min`, `max`, a box as they find it).
- `projection.rs`: points through the projection (`flats`), a curved plane's inverse (`unflat`),
  a long side cut every degree (`densified`), a curved plane's ring thinned on the atlas's grid (`before`).
- `clip.rs`: cut to the frame, put on the page and thinned, wrapped round the 180th meridian,
  copied a turn east or west.
- `seams.rs`: a ring's sides along the 180th meridian or round the pole, and its sides but those.
- `rings.rs`: a layer's rings, each its parts as `map-clip` draws them; rings' sizes.
- `lines.rs`: lines' runs within the frame; routes' ways.
- `shapes.rs`: polygons with their holes.
- `page.rs`: points on the page, within the frame or not, where a name goes.
- `land.rs`: points within rings, a name's spots on its land.
- `names.rs`: the names nearest one the atlas lacks (letters as Typst's `clusters`:
  unicode-segmentation at Typst's version).
- `arcs.rs`: rings stored in arcs put back.
- Tests alone: `testing.rs`, `exact.rs`, `malformed.rs`, `snapshots.rs` (below).

### Its tests

`cargo test` in `plugin/` (on the machine's own target):

- each module's `tests`: its behaviour (a ring cut on a bound, wrapped at the edge, its seams,
  CBOR's half floats, the names' clusters…);
- exact bits (`f64::to_bits`, `testing.rs`'s `check_bits`): `calc.rs`'s `pow_int` and `round0`,
  each projection's `flats` and each curved plane's `unflat` on a grid (the 180th meridian, the
  poles, the antipode, Lambert's middle);
- `exact.rs`: the arithmetic on numbers of no exact binary form (`cut`, `densified`, `thinned`,
  to the bit) and its ties (a point on a cell's edge, two places as near);
- `snapshots.rs`: every call's whole answer, called as Typst calls it, on seven maps as Typst
  makes them (`src/fixtures/<map>/`: Typst's own arguments cut to a few items, and their configs),
  each answer's length and hash in `src/fixtures/answers.txt`;
- `malformed.rs`: what Typst never sends, refused and named, never a panic (a key missing or
  unknown at each level, each projection Typst picks read, a length of 2^32 or more);
- `testing.rs`: their fixtures (projections and maps as `frame.typ` makes them, configs by level
  as `plugin.typ` builds them, `config_of`; CBOR as Typst writes it and as it never does).

A snapshot failing means the arithmetic changed. Compare the maps first: `tests/atlas_typst.py`'s
`compile_svg` draws a map with the checkout's packages, `geometry.wasm` included; write the SVGs
of the examples and of a few maps of each projection (equirectangular across the 180th meridian,
Equal Earth, Albers, Lambert, both poles) with the plugin before the change and after it, and
`cmp` them. Only when they are the same, take the bits the failing test prints, and the answers'
file anew: `UPDATE_SNAPSHOTS=1 cargo test snapshots` (the answers now in
`target/answer-snapshots/`, to compare).

### Building it

```sh
rustup toolchain install 1.100.1 --target wasm32-unknown-unknown  # plugin/rust-toolchain.toml's
tools/plugin.sh  # a clean release build, copied to packages/notosaurus-atlas/geometry.wasm
```

The committed `geometry.wasm` is CI's build: the `plugin` job of `tests.yml` builds it again with
that toolchain and fails when it differs from the committed one; its artifact `geometry-wasm` is
the build to commit (`gh run download <run id> --name geometry-wasm --dir
packages/notosaurus-atlas`). rustup's 1.100.1 builds the same bytes on any machine; another
install of Rust (a distribution's) the same arithmetic in other bytes: fine to try a change, never
committed. A comment is no change, but a line added or removed is: the panics' locations (file,
line, column) are in the bytes. The job runs `cargo fmt --check`, `cargo clippy -- -D warnings` and `cargo test` too;
`Cargo.toml`'s `[lints.clippy]` allows the lints whose fixes rewrite a float's arithmetic
(`mul_add`, `hypot`, `midpoint`, `clamp`): never take such a fix.

A change: `plugin/src/` and the Typst that calls it (`plugin.typ`, its callers in the table),
built with `tools/plugin.sh`, tried (`cargo test`, `pytest -n auto`, the SVGs), CI's
`geometry.wasm` committed.

### Its errors

A refusal names its call first, then what is wrong, then that it is a bug: `rings: config: clip:
no step (a bug of notosaurus-atlas: please report it at …)` (`lib.rs`'s `called` and `BUG`). A
map's author never meets one: the package checks the map's options and refuses them first, in its
own words; the plugin refuses only what Typst should never have sent it.

## Releasing

Releases are made by CI. After every merge on `main`, `.github/workflows/draft-release.yml` keeps a
draft GitHub release ready for the packages' version: both archives built from `main` (from the
release `sources`, no server asked), checked to hold the commit's own files, tested, the manuals
compiled, the four attached with their sha256 in the notes, downloaded back and compared
(`tools/release.sh --draft`). The notes begin with the version's section of
[CHANGELOG.md](CHANGELOG.md), kept by hand (`tools/changelog_section.py`): a draft without one
says it is still to be written; a release without one stops. The version is raised as soon as the
last one is published: `version` in both `typst.toml` (and the version the history's
`internal.typ` imports, the examples', the manuals' and the READMEs' imports) in a pull request, so
that a draft of the next one is kept after every merge. To release: write the version's section
of the changelog in a pull request; once it is merged and the draft made again, publish the draft on
GitHub, which tags `v<version>` at that commit.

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
