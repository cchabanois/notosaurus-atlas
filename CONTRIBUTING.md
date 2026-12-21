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
  (committed and shipped, with `LICENSE-Rust`): [its README](plugin/README.md).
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

The reference maps (`tests/maps/*.typ`, each a map's body, drawn as the tests draw maps: those
named `past-…` with notosaurus-atlas-history, `tests/maps/shapes.geojson` the GeoJSON they read)
are drawn by `tests/test_svg_references.py` and compared byte for byte with
`tests/fixtures/svg-references.json`: each map's SVG's sha256, or a map refused, its message. They
hold every projection and option, the past's years, the 180th meridian, enclaves, a map in a
grid's cell and in a text right to left, names the atlas lacks. A refactoring keeps them all the
same; a map that differs fails, its new SVG written to `tests/out/svg-references/<map>.svg`
(ignored by git). A change of drawing meant is looked at map by map before its references are
taken, as the plugin's answers are ([plugin/README.md](plugin/README.md), Its tests):

```sh
# before the change (a checkout of main): every map's SVG
UPDATE_SVG_REFERENCES=1 .venv/bin/pytest -n auto tests/test_svg_references.py
# then keep tests/out/svg-references/ aside, and after the change, the same: the reference file
# written anew, the maps whose result changed named, every map's SVG in tests/out/svg-references/
UPDATE_SVG_REFERENCES=1 .venv/bin/pytest -n auto tests/test_svg_references.py
```

Look at each map it names, before and after; then commit `tests/fixtures/svg-references.json`. A
map added to `tests/maps/` (or removed) takes (or loses) its reference the same way. The hashes
hold on any machine: the data is built byte for byte the same (CI's own build too), the fonts are
`tests/fonts/`, Typst is `requirements-dev.txt`'s; the map's import (the packages' version) is
`compile_svg`'s, so a version raised changes no map.

The examples (`packages/<name>/examples/*.typ`) are drawn by the tests too, each against the
image beside it: after a change to an example or to a `lib.typ` that changes how it draws, make
the images again and commit them.

```sh
.venv/bin/python tools/docs.py images           # each example's PNG beside it
.venv/bin/python tools/docs.py manual notosaurus-atlas manual.pdf  # a package's manual
.venv/bin/python tools/docs.py site _site       # the documentation site, as Pages serves it
```

## The geometry plugin

A map's geometry (its points through the projection, cut to the frame, put on the page; on land;
the names nearest one the atlas lacks) runs in a WebAssembly plugin written in Rust: `plugin/`,
built to `packages/notosaurus-atlas/geometry.wasm`, called from Typst by `plugin.typ`. Its
answers are byte for byte those of the Typst it replaced: a change keeps the maps' SVG the same.
The committed `geometry.wasm` is CI's build. Its calls, config, files, tests, build and errors:
[plugin/README.md](plugin/README.md).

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
