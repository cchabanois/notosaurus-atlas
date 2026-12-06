"""Print a version's section of CHANGELOG.md: its release notes on GitHub (tools/release.sh).

Usage: python tools/changelog_section.py 0.25.0 [--draft]
The section "## [0.25.0]" (its title's date, if any, aside); none: an error, the changelog to be
updated before the release (it is kept by hand); with --draft (CI's draft after each merge, the
version raised as soon as the last one is published), a line saying it is still to be written.
"""

import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"


def section(version: str, text: str) -> str | None:
    """The text under "## [<version>]", up to the next section; none when there is none."""
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## |^\[[^\]]+\]: |\Z)", text, re.M | re.S)
    return match.group(1).strip() if match else None


def notes(version: str, draft: bool = False) -> str:
    found = section(version, CHANGELOG.read_text(encoding="utf-8"))
    if not found and draft:
        return f"{version}'s changes are written in CHANGELOG.md before it is released."
    if not found:
        raise SystemExit(f"CHANGELOG.md has no section for {version}: write it before the release")
    return found


if __name__ == "__main__":
    print(notes(sys.argv[1], draft="--draft" in sys.argv[2:]))
