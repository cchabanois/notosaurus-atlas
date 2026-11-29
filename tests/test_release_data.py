"""Which release's data the tests and the site draw with (tools/release_data.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from release_data import chosen

TAGS = ["v0.22.0-rc.2", "v0.22.0-rc.1", "v0.21.0", "v0.21.0-rc.1", "v0.20.0", "v0.9.0", "docs"]


def test_the_packages_version_first_its_final_release_after_its_pre_releases():
    assert chosen(TAGS, "0.22.0") == "v0.22.0-rc.2"
    assert chosen(["v0.22.0", *TAGS], "0.22.0") == "v0.22.0"
    assert chosen([*TAGS, "v0.22.0-rc.10"], "0.22.0") == "v0.22.0-rc.10"


def test_a_version_not_released_yet_draws_on_the_newest_before_it():
    """0.22.1 (no data of its own): 0.22.0's newest, never the latest final release (0.21.0,
    whose data the code of 0.22 cannot read); a later version's never."""
    assert chosen(TAGS, "0.22.1") == "v0.22.0-rc.2"
    assert chosen([*TAGS, "v0.23.0-rc.1"], "0.22.1") == "v0.22.0-rc.2"
    assert chosen(TAGS, "0.10.0") == "v0.9.0"
    assert chosen(TAGS, "0.1.0") is None
