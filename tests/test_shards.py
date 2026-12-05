"""CI's shares of the tests (conftest.py's `shared`, ATLAS_SHARD): every test in one share."""

import pytest
from conftest import shared


def test_every_test_in_one_share_and_the_heavy_files_spread():
    """Three shares: each test in exactly one, every file's tests over all three (test_map.py's,
    the heaviest, not all in one job)."""
    ids = [f"tests/test_map.py::test_{k}" for k in range(30)] + [f"tests/test_cache.py::test_{k}" for k in range(4)]
    shares = [shared(ids, f"{i}/3") for i in range(3)]
    assert set().union(*shares) == set(ids) and sum(len(s) for s in shares) == len(ids)
    assert all(len([t for t in s if "test_map" in t]) == 10 for s in shares)
    with pytest.raises(ValueError):
        shared(ids, "3/3")
