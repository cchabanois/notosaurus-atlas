"""What test_map_*.py (and test_history) share: the atlas's folder and what its map function
finds, and how a test reads a drawn map (its colours, names' boxes, rings, dashed lengths)."""

import itertools
import re

from atlas_typst import VERSION, atlas_folder, internals, read_data


def _fills(svg: str) -> list[str]:
    """The colours a map fills its shapes with (its text's black left out: the legend's)."""
    return [f for f in re.findall(r'fill="(#[0-9a-f]{6})"', svg) if f != "#000000"]


def _atlas_folder():
    """The atlas package as Typst reads it (unpacked), and its version."""
    return atlas_folder(), VERSION


def _query(function: str, items: tuple[str, ...], what: str) -> list:
    """What the atlas's `function` (read-routes, read-flows) finds for `items`, `what` taken
    from each (a Typst expression of `r`)."""
    data = f"preview/notosaurus-atlas/{VERSION}/"
    return internals(
        f"#let found = {function}(("
        + "".join(r + "," for r in items)
        + f'), (), cbor("{data}ways.cbor"), cbor("{data}waters.cbor"), cbor("{data}reliefs.cbor"))\n'
        f"#metadata(found.map(r => {what})) <found>\n"
    )


def _ways(*routes: str) -> list[list[tuple[float, float]]]:
    """Each route's way (its points, in degrees) as the map function finds it."""
    return [[(x / 100, y / 100) for x, y in way] for way in _query("read-routes", routes, "r.way")]


def _colours(svg: str) -> set[str]:
    return set(re.findall(r'(?:fill|stroke)="(#[0-9a-f]{6})"', svg))


def _point(name: str) -> tuple[float, float]:
    """A city's point in the atlas, in degrees (the first of that name)."""
    folder, _ = _atlas_folder()
    for c in read_data(folder / "atlas.cbor")["cities"]:
        if name in c["n"]:
            return c["x"] / 100, c["y"] / 100
    raise KeyError(name)


def _labels(svg: str) -> list[tuple[float, float, float, float]]:
    """The names' boxes on the map: x, y, width, height."""
    found = re.findall(
        r'<g transform="translate\(([-\d.]+) ([-\d.]+)\)"><path fill="#ffffff00"[^>]*d="M 0 0v ([\d.]+)h ([\d.]+)v', svg
    )
    return [(float(x), float(y), float(w), float(h)) for x, y, h, w in found]


def _atlas_value(tmp_path, expression: str):
    """What the atlas's map function computes, read back (a Typst value, as JSON)."""
    return internals(f"#metadata({expression}) <found>")


def _rings(svg: str) -> int:
    """How many small waters are ringed."""
    return len(re.findall(r'stroke="#1f5a8f"', svg))


def _apart(labels: list[tuple[float, float, float, float]]) -> bool:
    return all(
        a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]
        for a, b in itertools.combinations(labels, 2)
    )


def _dashed_length(svg: str) -> float:
    """How long the dashed lines are (a zone's outline), along their segments."""
    total = 0.0
    for d in re.findall(r'stroke-dasharray="[^"]*" d="([^"]+)"', svg):
        for dx, dy in re.findall(r"l ([-\d.]+) ([-\d.]+)", d):
            total += (float(dx) ** 2 + float(dy) ** 2) ** 0.5
    return total
