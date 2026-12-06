"""CHANGELOG.md, kept by hand: each release's notes are its version's section."""

import sys

import pytest
from atlas_typst import ROOT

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


def test_a_release_needs_its_section_a_draft_says_it_is_to_be_written():
    """A release's notes are its version's section, written by hand before it is released: none,
    the release stops (tools/release.sh). CI's draft after each merge, the version raised as soon
    as the last one is published, says it is still to be written; a version released keeps its
    section."""
    assert changelog_section.notes("0.24.0")
    with pytest.raises(SystemExit, match=r"no section for 9\.9\.9"):
        changelog_section.notes("9.9.9")
    assert "written in CHANGELOG.md before it is released" in changelog_section.notes("9.9.9", draft=True)
