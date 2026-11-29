#!/bin/sh
# The data the tests and the site draw with, into dist/: the release of the packages' version
# (its newest pre-release, v<version>-rc.<n>, before the final one), else the latest release.
# A version's data is tried before its final release (its pull request, pinned by Notosaurus).
#
#   tools/release_data.sh [repository]   # gh signed in, or GH_TOKEN
set -eu
cd "$(dirname "$0")/.."
repository=${1:-cchabanois/notosaurus-atlas}
version=$(python3 -c 'import tomllib; print(tomllib.load(open("packages/notosaurus-atlas/typst.toml", "rb"))["package"]["version"])')
tag=$(gh release list --repo "$repository" --limit 100 --json tagName -q '.[].tagName' \
  | grep -E "^v$(echo "$version" | sed 's/\./\\./g')(-rc\.[0-9]+)?\$" | sort -V | sed -n '$p' || true)
# (the final v<version> sorts before its rc's: taken first when it exists)
if gh release view "v$version" --repo "$repository" >/dev/null 2>&1; then tag=v$version; fi
echo "The data of ${tag:-the latest release}"
gh release download ${tag:+"$tag"} --repo "$repository" --pattern 'notosaurus-atlas-*.tar.gz' --dir dist --clobber
