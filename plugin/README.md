# The geometry plugin

notosaurus-atlas's geometry in Rust, built to WebAssembly (`packages/notosaurus-atlas/geometry.wasm`)
and called from Typst by `packages/notosaurus-atlas/plugin.typ`. The rest of the repository's
workings: [CONTRIBUTING.md](../CONTRIBUTING.md), [how it works](../docs/how-it-works.md).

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

## Its calls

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

## Its config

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

## Its files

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

## Its tests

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

A snapshot failing means the arithmetic changed. Compare the maps first:
`tests/test_svg_references.py` draws the reference maps (`tests/maps/`: every projection, across
the 180th meridian, both poles, every option, the past's years) with the checkout's packages,
`geometry.wasm` included, and compares their SVGs byte for byte with their references
(CONTRIBUTING.md, Tests); the examples are drawn by `tests/test_docs.py`. Only when they are the
same, take the bits the failing test prints, and the answers' file anew: `UPDATE_SNAPSHOTS=1 cargo
test snapshots` (the answers now in `target/answer-snapshots/`, to compare).

## Building it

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
built with `tools/plugin.sh`, tried (`cargo test`, `pytest -n auto`: the reference maps' SVGs), CI's
`geometry.wasm` committed.

## Its errors

A refusal names its call first, then what is wrong, then that it is a bug: `rings: config: clip:
no step (a bug of notosaurus-atlas: please report it at …)` (`lib.rs`'s `called` and `BUG`). A
map's author never meets one: the package checks the map's options and refuses them first, in its
own words; the plugin refuses only what Typst should never have sent it.
