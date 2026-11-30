"""The release whose data the tests and the site draw with (tools/release_data.sh): among the
repository's tags (one a line, on stdin), the newest at the packages' version or before it, a
final release after its pre-releases (v0.22.0 after v0.22.0-rc.2); none: an error, said.

  gh release list … | python3 tools/release_data.py packages/notosaurus-atlas/typst.toml
"""

import re
import sys
import tomllib
from pathlib import Path

TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?")


def order(tag: str) -> tuple[int, ...] | None:
    """A tag's place among the releases (a final one after its pre-releases); none for another tag."""
    found = TAG.fullmatch(tag.strip())
    if not found:
        return None
    major, minor, patch, rc = found.groups()
    return (int(major), int(minor), int(patch), int(rc) if rc is not None else sys.maxsize)


def chosen(tags: list[str], version: str) -> str | None:
    """The newest of `tags` at `version` or before it."""
    top = (*tuple(map(int, version.split("."))), sys.maxsize)
    known = [(o, t.strip()) for t in tags if (o := order(t)) is not None and o <= top]
    return max(known)[1] if known else None


def main() -> None:
    version = tomllib.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["package"]["version"]
    tag = chosen(sys.stdin.read().split(), version)
    if tag is None:
        sys.exit(f"No release of notosaurus-atlas at {version} or before it: its data is made by tools/atlas.py")
    print(tag)


if __name__ == "__main__":
    main()
