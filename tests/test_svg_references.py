"""Reference maps drawn byte for byte as before: each map of tests/maps/ (its body, drawn as
`compile_svg` draws it: the checkout's packages, the test fonts; notosaurus-atlas-history's map
when its name begins with `past-`, the files beside it readable: shapes.geojson) against
tests/fixtures/svg-references.json, its SVG's sha256 or, refused, its message.

A refactoring keeps every map the same; a change of drawing changes some. On a mismatch, the new
SVG is written to tests/out/svg-references/<map>.svg. A change meant: look at each map it
changes, then UPDATE_SVG_REFERENCES=1 writes the reference file anew (conftest.py, once every map
is drawn) and every map's SVG to tests/out/svg-references/ (CONTRIBUTING.md, Tests)."""

import hashlib
import json
import os

import pytest
from atlas_typst import ROOT, Refused, compile_svg, packages

MAPS = ROOT / "tests" / "maps"
REFERENCES = ROOT / "tests" / "fixtures" / "svg-references.json"
OUT = ROOT / "tests" / "out" / "svg-references"
UPDATE = bool(os.environ.get("UPDATE_SVG_REFERENCES"))
NAMES = sorted(path.stem for path in MAPS.glob("*.typ"))
# (the files a map may read beside it, by their names)
FILES = {path.name: path.read_bytes() for path in MAPS.iterdir() if path.suffix != ".typ"}


def drawn(name: str) -> tuple[dict[str, str], str | None]:
    """The map's result as the reference file keeps it ({"svg": its sha256} or {"refused": its
    message}), and its SVG."""
    body = (MAPS / f"{name}.typ").read_text(encoding="utf-8")
    try:
        svg = compile_svg(body, past=name.startswith("past-"), files=FILES)
    except Refused as e:
        return {"refused": str(e).replace(str(packages()), "<packages>")}, None
    return {"svg": hashlib.sha256(svg.encode("utf-8")).hexdigest()}, svg


def references() -> dict[str, dict[str, str]]:
    return json.loads(REFERENCES.read_text(encoding="utf-8")) if REFERENCES.is_file() else {}


def test_every_map_has_its_reference_and_every_reference_its_map():
    if UPDATE:
        pytest.skip("UPDATE_SVG_REFERENCES: the reference file written anew")
    known = references()
    assert sorted(known) == NAMES, (
        f"maps without a reference: {sorted(set(NAMES) - set(known))}; references without a map: "
        f"{sorted(set(known) - set(NAMES))} (UPDATE_SVG_REFERENCES=1: CONTRIBUTING.md, Tests)"
    )


@pytest.mark.parametrize("name", NAMES)
def test_a_reference_map_draws_as_its_reference(name):
    found, svg = drawn(name)
    if UPDATE or found != references().get(name):
        OUT.mkdir(parents=True, exist_ok=True)
        if svg is not None:
            (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
    if UPDATE:
        # (each map's result, gathered into the reference file once every map is drawn: conftest.py)
        (OUT / f"{name}.json").write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
        return
    expected = references().get(name)
    assert expected is not None, f"{name}: no reference (UPDATE_SVG_REFERENCES=1: CONTRIBUTING.md, Tests)"
    if "refused" in expected or "refused" in found:
        assert found == expected, f"tests/maps/{name}.typ: {found}, its reference {expected}"
    else:
        assert found == expected, (
            f"tests/maps/{name}.typ draws another SVG than its reference: tests/out/svg-references/{name}.svg. "
            "A change of drawing meant: look at it, then UPDATE_SVG_REFERENCES=1 (CONTRIBUTING.md, Tests)"
        )


def gathered() -> list[str]:
    """The reference file written anew from the results the maps drawn wrote (UPDATE_SVG_REFERENCES:
    conftest.py, once every map is drawn): each map's that was drawn, the others' kept, a map gone
    left out. The maps whose result changed."""
    old = references()
    new = {name: old[name] for name in NAMES if name in old}
    for name in NAMES:
        result = OUT / f"{name}.json"
        if result.is_file():
            new[name] = json.loads(result.read_text(encoding="utf-8"))
            result.unlink()
    REFERENCES.parent.mkdir(parents=True, exist_ok=True)
    # (a map a line, by their names)
    lines = [f"  {json.dumps(name)}: {json.dumps(new[name], ensure_ascii=False)}" for name in sorted(new)]
    REFERENCES.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    return sorted(name for name in new.keys() | old.keys() if new.get(name) != old.get(name))
