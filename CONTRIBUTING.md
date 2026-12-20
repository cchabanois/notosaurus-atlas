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

The map's geometry runs in a WebAssembly plugin (`plugin/src/`, loaded by `plugin.typ` as
`geometry-plugin` and called there alone, a Typst function each, `plugin-rings` …
`plugin-nearest`): every point the map puts through its projection (Equal Earth, Albers, Lambert,
polar) or on a projection's page, every point tested on land. A call works out a layer at once,
never a point (the crossing costs some 0.1 ms a call): `rings` each ring a map fills or outlines
(its long sides cut every degree, thinned on the atlas's grid, cut to the frame, a copy a turn
east or west, Equal Earth's cut at the 180th meridian, put on the page and thinned there, its
seams along the meridian found, its sides but the seams as lines: `map-clip`'s `rings` and
`ring-parts`, `draw.typ`'s lands, seas, regions, borders, outlines, lakes), `shapes` polygons with their
holes for one path each (the elevation's tints, a veil: `shape-paths`), `lines` lines' runs within
the frame, through the plane or a turn east or west, thinned (rivers, dashed borders, a zoom
inset's rivers, the polar circle: `lines-of`), `ways` routes' ways (`ways-of`), `project` points
on the projection's plane (the frame's fitting, the scale bar: `flats`), `paged` points on the
page, a shape's all on one side of the world (cities, names, the grid, the parallels, zones,
lines: `map-page`'s `pages` and `shape-pages`, `map-projection`'s `plane-pages`), `inside` points
within the frame (`insides`), `places` where a name goes (`places-of`, `river-places`),
`spots_on_land` a country's name's spots on its land, all of a name's at once (the label search's:
each spot's corners and sides' middles back on the atlas, through a curved plane's inverse, a
turn east or west too: `map-page`'s `spots-on-land`), `on_land` points within rings
(`within-rings`: a country's place on its largest land, a zoom's title's region, a zoom inset's
corner, a locator's corner, a veil's enclaves, a past year's states on a country of today), `nearest` the names nearest one
the atlas lacks (`names.typ`'s `nearest-names`: every key of every place measured against it at
once, its letters Typst's `clusters`, unicode-segmentation at Typst's version), `sizes` rings' sizes for
the largest first (`largest-first`), `arced` rings stored in arcs put back (data.typ's `arced`: a
country's regions, its fine outlines, a past year's states). Each reads a ring or a line as its
points or by delta, as the atlas's files store it (`cbor.rs`'s `points`): the atlas's rings stay
so in Typst, read back there only where Typst reads their points (data.typ's `points-of`: a
locator, a zone's sides, a frame's fitting). It answers Typst code,
its lengths raw (`v*r`, `r` a 127th of a point: as Typst keeps a length), read with `eval`;
`project` answers CBOR, floats, read with `cbor`; `on_land` and `spots_on_land` a byte a point or
a spot (1: on land), read with `array`; `arced` CBOR, each ring by delta, read with `cbor`: each
read back by its function in `plugin.typ`, which encodes what it is given and answers at once
when it is given nothing, the map's settings handed to it by name (`config:`, the bytes of one
of `plugin.typ`'s configs, encoded once). Everything else stays in Typst: what is shown and framed,
the projection's choice and frame (`pick-projection`, `fitted`, the inverse `unflat`: the
plugin's own copy for names' spots alone), the labels' placement and `measure`, the options and
their refusals, the equirectangular page's points (`px`, `py`, `seen-x`: no projection), a
route's pieces across the meridian (`seam-pieces`).

Its numbers are Typst's to the last digit: f64 in the same order as the Typst it replaced,
Typst's own `libm` (the version Typst's `Cargo.lock` has: `calc.sin`, `cos`, `asin`), its `powi`
and `round`. A change keeps them so: the maps' SVG the same, byte for byte, before and after
(compile the examples and a few maps of each projection on both, `cmp`).

Its tests, `cargo test` in `plugin/` (on the machine's own target; `testing.rs` their fixtures: projections, maps and their config
by level as `plugin.typ` builds it (`config_of`), CBOR as Typst writes it and as it never does; `malformed.rs` what Typst never
sends refused, named: each level's settings missing or unknown, each projection Typst picks read),
pin it: each module's `tests`, its behaviour (a ring cut on a bound, wrapped at the edge, its seams,
a point on a ring's side, CBOR's half floats, the names' clusters), and snapshots of the exact
bits (`f64::to_bits`) of `calc.rs`'s `pow_int` and `round0`, each projection's `flats` and each
curved plane's `unflat` on a grid (the 180th meridian, the poles, the antipode, Lambert's middle);
`exact.rs` the drawing's arithmetic on numbers of no exact binary form (`cut`, `densified`,
`thinned`, to the bit) and its ties (a point on a cell's edge, two places as near); `snapshots.rs`
every function's whole answer, called as Typst calls it, on seven maps as Typst makes them
(equirectangular across the 180th meridian, Equal Earth, Albers, Lambert, both poles:
`src/fixtures/`, Typst's own arguments cut to a few items, and calls built on their rings), each
answer's length and hash in `src/fixtures/answers.txt`. A snapshot failing means the arithmetic
changed: compare the maps' SVG before and after first, and take the numbers it prints only when
they are the same (the answers: `UPDATE_SNAPSHOTS=1 cargo test snapshots` writes their file anew,
the answers now in `target/answer-snapshots/`, to compare). The `plugin` job runs them, with
`cargo fmt --check` and `cargo clippy -- -D warnings`; `Cargo.toml` allows Clippy's lints whose
fixes rewrite a float's arithmetic (`mul_add`, `hypot`, `midpoint`, `clamp`).

Its files, as the Typst's: `lib.rs` the functions Typst calls (each reads what it is given,
calls the module it serves, writes its answer: each item's keys read beside the code using them),
`map.rs` the map's settings by level, as `plugin.typ`'s builders make them (`projection-config`
the projection, `page-config` the page and the projection, `clip-config` the clip, the page and
the projection: `Projection`, `Page`, `Clip`), each call reading the levels it needs (`project`
the projection, `paged` and `inside` the page, the rest the clip: `Map<()>`, `Map<Clip>`), each
whole, a setting missing or unknown refused, named (`config: clip: no step`, `config: page:
unknown key k`); a point on the page and back, a point or a box against the frame, `rings.rs` a
layer's rings as map-clip's `rings` and `ring-parts` draw them (map-clip's prepare and ring and
one-ring's, once) and their sizes (largest-first), `projection.rs` points through the projection
and a curved plane's back (map-projection's flats, plane-of's unflat; map-projection's densified
and map-clip's before, once), `clip.rs` cut to the frame, put on the page and thinned, wrapped
round the 180th meridian, copied a turn east or west (map-clip's, once), `seams.rs` a ring's sides
along the 180th meridian (meridian-sides and seam-side, once `geometry.typ`'s) and its sides but
the seams (one-ring's unseamed, once), `lines.rs` lines (map-clip's runs, line-runs and stroked,
one-ring's on-plane, draw-routes' ways, once), `shapes.rs` polygons with their holes (map-clip's
shape-paths), `page.rs` the atlas's points on the page and where a name goes (map-page's pages,
shape-pages, place-of and river-places; map-projection's insides), `land.rs` points on land
(`geometry.typ`'s within-rings, map-page's spots-on-land: a name's spots back on the atlas),
`names.rs` the names nearest one the atlas lacks (`geometry.typ`'s distance and `names.typ`'s
own-words, once), `arcs.rs` rings stored in arcs put back (data.typ's arced, once), `calc.rs`
Typst's own arithmetic (`calc.pow`, `round`, `min`, `max`, a box as they find it), `cbor.rs` what
Typst sends (a config's settings read strictly by key, `Settings`), `answer.rs` what it is answered (written as it is
worked out, its numbers checked finite as they are written).

To change it: edit `plugin/src/` (and the Typst that calls it: `plugin.typ`, its calls and its
settings, `map.rs`'s readers' match; then what calls them: `frame.typ`'s `map-projection`,
`map-clip` and `map-page`, `geometry.typ`'s `within-rings`, `names.typ`'s `nearest-names`, `data.typ`'s `arced`, `draw.typ`'s `largest-first`), build it with `tools/plugin.sh`
(rustup's toolchain of `plugin/rust-toolchain.toml`: `rustup toolchain install 1.100.1 --target
wasm32-unknown-unknown`), try it (`pytest -n auto`, the SVGs).
The committed `geometry.wasm` is CI's build: the `plugin` job of `tests.yml` builds it again with
that toolchain and fails when it differs from the committed one; its artifact `geometry-wasm` is the
build to commit (`gh run download <run id> --name geometry-wasm --dir packages/notosaurus-atlas`).
rustup's 1.100.1 builds the same bytes on any machine; another install of Rust (a distribution's)
the same arithmetic in other bytes (its standard library names its sources by its own paths):
fine to try a change, never committed.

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
