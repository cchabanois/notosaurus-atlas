#!/bin/sh
# A release of the atlas: its two archives built (tools/atlas.py, its arguments given to it: a
# sources' folder, --refresh-history), checked (the archives' own files the checkout's), tested,
# the manuals (docs/manual.typ, docs/manual-history.typ) compiled on them; then a draft GitHub
# release at the checkout's commit, the archives and the manuals attached, downloaded back and
# their sha256 compared, and
# only then published: the tag v<version> (the packages' typst.toml, one version for both) is
# made by that publication, never pushed before a whole release. Run from a clean checkout of
# main as origin has it, gh signed in. The sources are kept in the machine's sources folder
# (tools/atlas.py: downloaded once per machine), unless a folder is given. Notosaurus then takes
# them with its tools/atlas_fetch.py.
#
#   tools/release.sh [--rc <n> | --draft] [--dry-run] [folder] [--refresh-history]
#   tools/release.sh [--rc <n> | --draft] [--dry-run] --upload <folder>   # archives built already, in <folder>
#
# --rc <n>: a pre-release, v<version>-rc.<n>, of the checkout's branch as origin has it (data to
# try in Notosaurus before the release); --draft: the release left a draft, published by hand on
# GitHub (the tag made then), the version's draft of before replaced, another version's deleted:
# what CI does after each merge on main (.github/workflows/draft-release.yml), nothing done
# once the version is released; --dry-run: everything but what GitHub is told, said. A draft of
# the version (CI's) is replaced by the release made.
# The sources the build read and the release `sources` lacks are added to it first
# (tools/atlas_sources.py publish): every release made again from them.
set -eu
cd "$(dirname "$0")/.."
python=${PYTHON:-python3}
rc= dry= upload= draft=
while [ $# -gt 0 ]; do
  case $1 in
    --rc) rc=$2; shift 2 ;;
    --draft) draft=1; shift ;;
    --dry-run) dry=1; shift ;;
    --upload) upload=$2; shift 2 ;;
    *) break ;;
  esac
done
if [ -n "$rc" ] && [ -n "$draft" ]; then
  echo "--rc and --draft: a pre-release is published at once, the release left a draft; one of them." >&2
  exit 1
fi
version=$("$python" -c 'import tomllib; print(tomllib.load(open("packages/notosaurus-atlas/typst.toml", "rb"))["package"]["version"])')
tag=v$version${rc:+-rc.$rc}
github() {  # what GitHub is told: said only, with --dry-run
  if [ -n "$dry" ]; then echo "(dry run) gh $*"; else gh "$@"; fi
}
clean() {
  if [ -n "$(git status --porcelain)" ]; then
    echo "The checkout has changes$1: commit them first." >&2
    git status --short >&2
    exit 1
  fi
}
clean ""
# (the commit released is the one origin has: main's, or a pre-release's branch's)
branch=$(git rev-parse --abbrev-ref HEAD)
if [ -z "$rc" ] && [ "$branch" != main ]; then
  echo "A release is made from main, not $branch (a pre-release: --rc <n>)." >&2
  exit 1
fi
git fetch --quiet origin "$branch"
sha=$(git rev-parse HEAD)
if [ "$sha" != "$(git rev-parse "origin/$branch")" ]; then
  echo "HEAD ($sha) is not origin/$branch: pull or push first." >&2
  exit 1
fi
# (a draft has no tag: CI's draft of this version, replaced below; a release published, or a tag)
drafted=$(gh release view "$tag" --json isDraft -q .isDraft 2>/dev/null || true)
if [ "$drafted" = false ] || git ls-remote --exit-code --tags origin "refs/tags/$tag" >/dev/null 2>&1; then
  if [ -n "$draft" ]; then
    echo "$tag is released already: no draft until the packages' version is raised (their typst.toml)."
    exit 0
  fi
  echo "$tag is released already (or tagged): raise the packages' version (their typst.toml)." >&2
  exit 1
fi
if [ -n "$upload" ]; then
  dist=$upload
else
  "$python" tools/atlas.py "$@"
  dist=dist
  # (a build may write the lists it keeps, tools/atlas-*.json: those committed first, the
  # release's commit holding what made it)
  clean " the build made"
fi
present=$dist/notosaurus-atlas-$version.tar.gz
past=$dist/notosaurus-atlas-history-$version.tar.gz
for archive in "$present" "$past"; do
  if [ ! -f "$archive" ]; then
    echo "No $archive (the packages' version: $version)." >&2
    exit 1
  fi
done
# The archives' own files (lib.typ, internal.typ, typst.toml, the licences…) the checkout's:
# never an archive of another commit uploaded as this one's
"$python" tools/release_check.py "$present" "$past"
ATLAS_DIST=$dist "$python" -m pytest -n auto -q
manual=$dist/notosaurus-atlas-manual-$version.pdf
past_manual=$dist/notosaurus-atlas-history-manual-$version.pdf
ATLAS_DIST=$dist "$python" tools/docs.py manual notosaurus-atlas "$manual"
ATLAS_DIST=$dist "$python" tools/docs.py manual notosaurus-atlas-history "$past_manual"
sums=$(cd "$dist" && sha256sum "notosaurus-atlas-$version.tar.gz" "notosaurus-atlas-history-$version.tar.gz" \
  "notosaurus-atlas-manual-$version.pdf" "notosaurus-atlas-history-manual-$version.pdf")
title="notosaurus-atlas $version${rc:+ (release candidate $rc)}"
# (what changed: the version's section of CHANGELOG.md, written by hand before the release; none,
# the release stops here, CI's draft says it is still to be written)
changes=$("$python" tools/changelog_section.py "$version" ${draft:+--draft})
notes="$changes

The Typst packages notosaurus-atlas $version (today's maps) and notosaurus-atlas-history $version (maps of a past year): unpack each in a packages folder as preview/<name>/$version/. The manuals: notosaurus-atlas-manual-$version.pdf and notosaurus-atlas-history-manual-$version.pdf.

sha256:
\`\`\`
$sums
\`\`\`"
# The sources it was made from kept on GitHub first (tools/atlas_sources.py; built here only:
# --upload's were read on the machine that built them, published there)
if [ -z "$upload" ]; then
  "$python" tools/atlas_sources.py publish --dist "$dist" ${dry:+--dry-run}
fi
# A draft first, at the commit checked: nothing public, no tag yet (the version's draft of
# before replaced; with --draft, another version's, never published, deleted)
if [ "$drafted" = true ]; then
  github release delete "$tag" --yes
fi
if [ -n "$draft" ]; then
  gh release list --json tagName,isDraft,isPrerelease -q '.[] | select(.isDraft and (.isPrerelease | not)) | .tagName' |
    while read -r other; do
      if [ "$other" != "$tag" ]; then github release delete "$other" --yes; fi
    done
fi
github release create "$tag" "$present" "$past" "$manual" "$past_manual" --draft --target "$sha" --title "$title" \
  --notes "$notes" ${rc:+--prerelease}
# Its assets downloaded back, each the one built
if [ -z "$dry" ]; then
  back=$(mktemp -d)
  gh release download "$tag" --dir "$back" --pattern 'notosaurus-atlas-*'
  (cd "$back" && printf '%s\n' "$sums" | sha256sum --check --strict) || {
    echo "The draft $tag's assets are not the ones built: left as a draft, nothing published." >&2
    exit 1
  }
fi
if [ -n "$draft" ]; then
  echo "The draft $tag is ready at $sha: published on GitHub when the version is (the tag made then)."
  exit 0
fi
# Published: the tag made now, at that commit
github release edit "$tag" --draft=false
echo "Released $tag at $sha."
