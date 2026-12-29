"""The past years' steps (tools/atlas.py) never hold every year's outlines at once: some 600 MB
each read, more in all than the machine CI builds on."""

import sys

from atlas_typst import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import atlas
import atlas_cache


def test_no_step_reads_two_layers_outlines(monkeypatch):
    read: dict[str, list[str]] = {}  # each step's sources, by its name

    class Watched(atlas_cache.Cache):
        def step(self, function, *inputs, name=None, **params):
            made = super().step(function, *inputs, name=name, **params)
            read[made.name] = [i.name for i in inputs if isinstance(i, atlas_cache.Source)]
            return made

    cache = Watched(None)
    state = {"type": "relation", "id": 1, "tags": {"wikidata": "Q1"}, "members": [{"geometry": []}]}

    def source(name, url=None, query=None, date=None):
        return cache.source(name, lambda: {"elements": [state]}, name)

    monkeypatch.setattr(atlas, "on", lambda tags, day: True)
    monkeypatch.setattr(atlas, "check_ohm_credited", lambda used: None)
    asked = []
    monkeypatch.setattr(atlas, "wikidata_items", lambda folder, refresh, ids, titles: asked.append(ids) or {})
    nothing = cache.value("nothing", {})
    layers = atlas._past_layers(cache, source, None, False, nothing, nothing, nothing)

    assert set(layers) == set(atlas.LAYERS) and "Q1" in asked[0]
    many = {name: of for name, of in read.items() if sum(s.removesuffix(".json")[4:].isdigit() for s in of) > 1}
    assert many == {}


def test_a_layer_said_without_its_outlines():
    state = {"type": "relation", "id": 1, "tags": {"name": "A"}, "members": [{"geometry": [1, 2]}], "bounds": {}}
    assert atlas._said_of({"elements": [state]}) == {"elements": [{"type": "relation", "id": 1, "tags": {"name": "A"}}]}
