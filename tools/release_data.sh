#!/bin/sh
# The data the tests and the site draw with, into dist/: the release of the packages' version
# (its final one, else its newest pre-release v<version>-rc.<n>), else the newest release or
# pre-release of an earlier version (a patch that changes no data: 0.22.1 drawn on 0.22.0's).
# A version's data is tried before its final release (its pull request, pinned by Notosaurus).
# A failure (gh not signed in, no release at all) stops it, said: never another's data quietly.
#
#   tools/release_data.sh [repository]   # gh signed in, or GH_TOKEN
set -eu
cd "$(dirname "$0")/.."
repository=${1:-cchabanois/notosaurus-atlas}
tags=$(gh release list --repo "$repository" --limit 100 --json tagName -q '.[].tagName')
tag=$(printf '%s\n' "$tags" | python3 tools/release_data.py packages/notosaurus-atlas/typst.toml)
echo "The data of $tag"
gh release download "$tag" --repo "$repository" --pattern 'notosaurus-atlas-*.tar.gz' --dir dist --clobber
