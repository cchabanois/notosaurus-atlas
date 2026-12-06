"""CHANGELOG.md, kept by hand: each release's notes are its version's section."""

import sys

import pytest
from atlas_typst import ROOT, VERSION

sys.path.insert(0, str(ROOT / "tools"))
import changelog_section

TEXT = """# Changelog

## [0.25.0] - 2027-01-10

### Added

- A thing.

## [0.24.0]

### Fixed

- Another.
"""


def test_a_versions_section_up_to_the_next():
    assert changelog_section.section("0.25.0", TEXT) == "### Added\n\n- A thing."
    assert changelog_section.section("0.24.0", TEXT) == "### Fixed\n\n- Another."
    assert changelog_section.section("0.2", TEXT) is None


def test_the_packages_version_has_its_section():
    """A release's notes are its section: the version the packages are has one (written by hand
    before the release), else the release stops (tools/release.sh)."""
    assert changelog_section.notes(VERSION)
    with pytest.raises(SystemExit, match=r"no section for 9\.9\.9"):
        changelog_section.notes("9.9.9")
