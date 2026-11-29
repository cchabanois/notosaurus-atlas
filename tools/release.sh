#!/bin/sh
# A release of the atlas: its two archives built (tools/atlas.py, its arguments given to it: a
# sources' folder, --refresh-history), tested, then tagged v<version> (the packages' typst.toml,
# one version for both) and attached to that GitHub release, their sha256 in the notes, with the
# manual (docs/manual.typ) compiled on them. Run from
# a clean checkout of main, gh signed in. The sources are kept in the machine's sources folder
# (tools/atlas.py: downloaded once per machine), unless a folder is given. Notosaurus then takes them with its tools/atlas_fetch.py.
#
#   tools/release.sh [folder] [--refresh-history]
#   tools/release.sh --upload <folder>   # archives built already (in <folder>), uploaded as they are
set -eu
cd "$(dirname "$0")/.."
python=${PYTHON:-python3}
version=$("$python" -c 'import tomllib; print(tomllib.load(open("packages/notosaurus-atlas/typst.toml", "rb"))["package"]["version"])')
tag=v$version
if [ -n "$(git status --porcelain)" ]; then
  echo "The checkout has changes: commit them first." >&2
  exit 1
fi
if gh release view "$tag" >/dev/null 2>&1; then
  echo "$tag is released already: raise the packages' version (their typst.toml)." >&2
  exit 1
fi
if [ "${1:-}" = "--upload" ]; then
  dist=$2
else
  "$python" tools/atlas.py "$@"
  dist=dist
fi
present=$dist/notosaurus-atlas-$version.tar.gz
past=$dist/notosaurus-atlas-history-$version.tar.gz
for archive in "$present" "$past"; do
  if [ ! -f "$archive" ]; then
    echo "No $archive (the packages' version: $version)." >&2
    exit 1
  fi
done
ATLAS_DIST=$dist "$python" -m pytest -n auto -q
manual=$dist/notosaurus-atlas-manual-$version.pdf
ATLAS_DIST=$dist "$python" tools/docs.py manual "$manual"
sums=$(cd "$dist" && sha256sum "notosaurus-atlas-$version.tar.gz" "notosaurus-atlas-history-$version.tar.gz")
git tag -a "$tag" -m "notosaurus-atlas $version"
git push origin "$tag"
gh release create "$tag" "$present" "$past" "$manual" --verify-tag --title "notosaurus-atlas $version" \
  --notes "The Typst packages notosaurus-atlas $version (today's maps, MIT AND Unicode-3.0) and notosaurus-atlas-history $version (maps of a past year, MIT AND GPL-3.0-only): unpack each in a packages folder as preview/<name>/$version/. The manual: notosaurus-atlas-manual-$version.pdf.

sha256:
\`\`\`
$sums
\`\`\`"
