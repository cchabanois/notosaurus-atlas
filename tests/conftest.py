"""The tests shared between CI's jobs (tests.yml's `shard`): ATLAS_SHARD="i/n" keeps the i-th of
n shares, each test in one share only, the same in every pytest-xdist worker."""

import os


def shared(nodeids: list[str], shard: str) -> set[str]:
    """The tests of the share `shard` ("i/n"): every n-th by their ids' order, from the i-th (the
    heavy files' tests spread over every share, not one share a file)."""
    i, n = (int(part) for part in shard.split("/"))
    if not 0 <= i < n:
        raise ValueError(f"ATLAS_SHARD={shard}: i/n, 0 <= i < n")
    return {nodeid for k, nodeid in enumerate(sorted(nodeids)) if k % n == i}


def pytest_collection_modifyitems(config, items):
    shard = os.environ.get("ATLAS_SHARD")
    if not shard:
        return
    kept = shared([item.nodeid for item in items], shard)
    config.hook.pytest_deselected(items=[item for item in items if item.nodeid not in kept])
    items[:] = [item for item in items if item.nodeid in kept]
