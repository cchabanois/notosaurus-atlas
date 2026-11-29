#!/bin/sh
# A release of the atlas: the archive built (tools/atlas.py, its arguments given to it: a
# sources' folder, --refresh-history), tested, then tagged v<version> (typst.toml's) and attached
# to that GitHub release, its sha256 in the notes. Run from a clean checkout of main, gh signed
# in. Notosaurus then takes it with its tools/atlas_fetch.py.
#
#   tools/release.sh [folder] [--refresh-history]
#   tools/release.sh --upload <archive>   # an archive built already, uploaded as it is
set -eu
cd "$(dirname "$0")/.."
python=${PYTHON:-python3}
version=$("$python" -c 'import tomllib; print(tomllib.load(open("typst.toml", "rb"))["package"]["version"])')
tag=v$version
if [ -n "$(git status --porcelain)" ]; then
  echo "The checkout has changes: commit them first." >&2
  exit 1
fi
if gh release view "$tag" >/dev/null 2>&1; then
  echo "$tag is released already: raise typst.toml's version." >&2
  exit 1
fi
if [ "${1:-}" = "--upload" ]; then
  archive=$2
  if [ "$(basename "$archive")" != "notosaurus-atlas-$version.tar.gz" ]; then
    echo "The archive must be notosaurus-atlas-$version.tar.gz (typst.toml's version)." >&2
    exit 1
  fi
else
  "$python" tools/atlas.py "$@"
  archive=dist/notosaurus-atlas-$version.tar.gz
fi
ATLAS_ARCHIVE=$archive "$python" -m pytest -n auto -q
sha=$(sha256sum "$archive" | cut -d' ' -f1)
git tag -a "$tag" -m "notosaurus-atlas $version"
git push origin "$tag"
gh release create "$tag" "$archive" --verify-tag --title "notosaurus-atlas $version" \
  --notes "The Typst package notosaurus-atlas $version: unpack it in a packages folder as preview/notosaurus-atlas/$version/.

sha256: \`$sha\`"
