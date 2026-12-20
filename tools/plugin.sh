#!/bin/sh
# The geometry plugin (plugin/, Rust) built to WebAssembly and put in notosaurus-atlas's folder
# (packages/notosaurus-atlas/geometry.wasm, committed and shipped: Typst Universe asks for its
# source beside it, plugin/). From a clean build, the toolchain of plugin/rust-toolchain.toml and
# its target (rustup target add wasm32-unknown-unknown); its sha256 printed.
#
#   tools/plugin.sh
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root/plugin"
cargo clean --release --target wasm32-unknown-unknown
cargo build --locked --release --target wasm32-unknown-unknown
cp target/wasm32-unknown-unknown/release/notosaurus_atlas_geometry.wasm "$root/packages/notosaurus-atlas/geometry.wasm"
sha256sum "$root/packages/notosaurus-atlas/geometry.wasm"
