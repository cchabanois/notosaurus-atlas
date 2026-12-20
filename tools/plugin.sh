#!/bin/sh
# The geometry plugin (plugin/, Rust) built to WebAssembly and put in notosaurus-atlas's folder
# (packages/notosaurus-atlas/geometry.wasm, committed and shipped: its source beside it, plugin/),
# from a clean build; its sha256 printed.
#
#   tools/plugin.sh
#
# The committed geometry.wasm is CI's build (tests.yml's `plugin` job, its `geometry-wasm`
# artifact): rustup's toolchain of plugin/rust-toolchain.toml (1.100.1, wasm32-unknown-unknown).
# The same toolchain from rustup builds the same bytes on any machine (the crates' own paths
# remapped below); another install of Rust (a distribution's) builds the same arithmetic but
# other bytes: its standard library, precompiled, names its sources by its own paths.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root/plugin"
cargo_home=${CARGO_HOME:-$HOME/.cargo}
export RUSTFLAGS="--remap-path-prefix=$cargo_home=/cargo --remap-path-prefix=$root=/notosaurus-atlas"
cargo clean --release --target wasm32-unknown-unknown
cargo build --locked --release --target wasm32-unknown-unknown
cp target/wasm32-unknown-unknown/release/notosaurus_atlas_geometry.wasm "$root/packages/notosaurus-atlas/geometry.wasm"
# (sha256sum, or macOS's shasum)
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "$root/packages/notosaurus-atlas/geometry.wasm"
else
  shasum -a 256 "$root/packages/notosaurus-atlas/geometry.wasm"
fi
