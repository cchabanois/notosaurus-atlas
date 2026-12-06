"""Print a version's section of CHANGELOG.md: its release notes on GitHub (tools/release.sh).

Usage: python tools/changelog_section.py 0.24.0
The section "## [0.24.0]" (its title's date, if any, aside); none: an error, the changelog to be
updated before the release (it is kept by hand).
"""

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"


def section(version: str, text: str) -> str | None:
    """The text under "## [<version>]", up to the next section; none when there is none."""
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## |^\[[^\]]+\]: |\Z)", text, re.M | re.S)
    return match.group(1).strip() if match else None


def notes(version: str) -> str:
    found = section(version, CHANGELOG.read_text(encoding="utf-8"))
    if not found:
        raise SystemExit(f"CHANGELOG.md has no section for {version}: write it before the release")
    return found


if __name__ == "__main__":
    print(notes(sys.argv[1]))
