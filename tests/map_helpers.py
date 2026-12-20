"""What test_map_*.py (and test_history) share: the atlas's folder and what its map function
finds, and how a test reads a drawn map (its colours, names' boxes and letters, marks, rings,
dashed lengths, the land under its dots)."""

import itertools
import re

from atlas_typst import VERSION, atlas_folder, internals, query, read_data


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
    # (the files by functions, as read-moving gives them)
    files = ", ".join(f'{{ let read = cbor("{data}{n}.cbor"); () => read }}' for n in ("ways", "waters", "reliefs"))
    return internals(
        f"#let found = {function}((" + "".join(r + "," for r in items) + f"), (), {files})\n"
        f"#metadata(found.at(0).map(r => {what})) <found>\n"
    )


def _ways(*routes: str) -> list[list[tuple[float, float]]]:
    """Each route's way (its points, in degrees) as the map function finds it."""
    return [[(x / 100, y / 100) for x, y in way] for way in _query("read-routes", routes, "r.way")]


def _colours(svg: str) -> set[str]:
    return set(re.findall(r'(?:fill|stroke)="(#[0-9a-f]{6})"', svg))


def _labels(svg: str) -> list[tuple[float, float, float, float]]:
    """The names' boxes on the map: x, y, width, height."""
    found = re.findall(
        r'<g transform="translate\(([-\d.]+) ([-\d.]+)\)"><path fill="#ffffff00"[^>]*d="M 0 0v ([\d.]+)h ([\d.]+)v', svg
    )
    return [(float(x), float(y), float(w), float(h)) for x, y, h, w in found]


def _atlas_value(expression: str, past: bool = False):
    """What the atlas's map function computes, read back (a Typst value, as JSON); with the
    history's internals too when `past`."""
    return internals(f"#metadata({expression}) <found>", past=past)


def _left_out(body: str, past: bool = False) -> list[list[dict]]:
    """What a lenient map left out, its metadata <notosaurus-atlas-left-out>: each map's list."""
    return query(body, "<notosaurus-atlas-left-out>", past)


def _size(svg: str) -> tuple[float, float]:
    """An SVG's width and height in points, as Typst wrote them."""
    found = re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', svg)
    assert found, svg[:200]
    return float(found.group(1)), float(found.group(2))


def _width(svg: str) -> float:
    return _size(svg)[0]


def _point(name: str) -> tuple[float, float]:
    """A city's point in the atlas, in degrees (the first of that name)."""
    folder, _ = _atlas_folder()
    for c in read_data(folder / "atlas.cbor")["cities"]:
        if name in c["n"]:
            return c["x"] / 100, c["y"] / 100
    raise KeyError(name)


def _height(svg: str) -> float:
    return _size(svg)[1]


def _dashed_path_length(svg: str) -> float:
    """How long every dashed path is (a zone's outline, its legend's sample: 34pt), whatever
    its segments (h, v, l)."""
    total = 0.0
    for d in re.findall(r'<path[^>]*stroke-dasharray="[^"]*"[^>]*\sd="([^"]+)"', svg):
        for kind, a, b in re.findall(r"([hvl]) ([-\d.]+)(?: ([-\d.]+))?", d):
            total += abs(float(a)) if kind in "hv" else (float(a) ** 2 + float(b) ** 2) ** 0.5
    return total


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


def _placed(svg: str) -> list[tuple[object, tuple[float, ...]]]:
    """Every element of the SVG with its transform on the page (a, b, c, d, e, f: an inset's map
    is a group within the map's, its names and marks where the page shows them)."""
    import xml.etree.ElementTree as ET

    def times(m, n):
        a, b, c, d, e, f = m
        p, q, r, s, t, u = n
        return (a * p + c * q, b * p + d * q, a * r + c * s, b * r + d * s, a * t + c * u + e, b * t + d * u + f)

    def own(element):
        found = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        for kind, args in re.findall(r"(\w+)\(([^)]*)\)", element.get("transform", "")):
            v = [float(x) for x in args.replace(",", " ").split()]
            step = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0) if kind == "translate" else tuple(v)
            found = times(found, step)
        return found

    out = []

    def walk(element, m):
        m = times(m, own(element))
        out.append((element, m))
        for child in element:
            walk(child, m)

    walk(ET.fromstring(svg), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    return out


DOT, PEAK, VOLCANO = "#d62f2f", "#6b4a1f", "#c8381e"  # (a city's dot, a peak's ▲, a volcano's: draw-marks')


def _marks(svg: str) -> list[tuple[float, float, float]]:
    """The marks on the page, each its centre and half its size: the cities' dots (a circle at
    its translation, 2.4 its radius) and the peaks' ▲ (8 wide, from its bottom left corner)."""
    found = []
    for element, (_, _, _, _, e, f) in _placed(svg):
        fill, d = element.get("fill"), element.get("d", "")
        # (a name's halo is in its colour stroked white too: its glyphs, never a path)
        if not element.tag.endswith("path") or element.get("stroke") != "#ffffff" or fill not in (DOT, PEAK, VOLCANO):
            continue
        if fill == DOT:
            r = float(re.match(r"M 0 0m 0 ([\d.]+)c", d).group(1))
            found.append((e + r, f + r, r))
        else:
            x, y = (float(v) for v in re.match(r"M 0 0m ([-\d.]+) ([-\d.]+)h", d).groups())
            found.append((e + x + 4, f + y - 3.2, 4.0))
    return found


def _path_box(d: str) -> tuple[float, float, float, float] | None:
    """A path's box (its points and control points), its commands relative or not: x0, y0, x1, y1."""
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtZz]|-?[\d.]+(?:e-?\d+)?", d)
    x = y = 0.0
    xs, ys = [], []
    command, i = "M", 0
    sizes = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "z": 0}
    while i < len(tokens):
        if tokens[i].isalpha():
            command, i = tokens[i], i + 1
            if command in "Zz":
                continue
        n = sizes[command.lower()]
        v = [float(t) for t in tokens[i : i + n]]
        i += n
        relative = command.islower()
        if command.lower() == "h":
            x = x + v[0] if relative else v[0]
        elif command.lower() == "v":
            y = y + v[0] if relative else v[0]
        else:
            for px, py in zip(v[0::2], v[1::2], strict=True):
                xs.append(x + px if relative else px)
                ys.append(y + py if relative else py)
            x, y = xs[-1], ys[-1]
        xs.append(x)
        ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _letters(svg: str) -> list[tuple[float, float, float, float]]:
    """Each name's letters on the page, their box as drawn (an accent above its box, a descender
    below: the names' boxes, `_labels`', are from the capitals' top to the baseline): x, y, width,
    height."""
    placed = _placed(svg)
    root = placed[0][0]
    glyphs = {}
    for element in root.iter():
        if element.tag.endswith("symbol"):
            path = next((p for p in element if p.tag.endswith("path")), None)
            glyphs[element.get("id")] = _path_box(path.get("d", "")) if path is not None else None
    transform = {id(element): m for element, m in placed}
    parent = {id(child): element for element in root.iter() for child in element}
    link = "{http://www.w3.org/1999/xlink}href"
    found = []
    for element, _ in placed:
        if not (element.tag.endswith("path") and element.get("fill") == "#ffffff00"):
            continue
        xs, ys = [], []
        for use in parent[id(element)].iter():
            box = glyphs.get((use.get(link) or "").lstrip("#")) if use.tag.endswith("use") else None
            # (its letters, not their white halo: one stroke wider)
            if box is None or use.get("stroke"):
                continue
            a, b, c, d, e, f = transform[id(use)]
            dx, dy = float(use.get("x", 0)), float(use.get("y", 0))
            for gx, gy in ((box[0], box[1]), (box[2], box[3]), (box[0], box[3]), (box[2], box[1])):
                xs.append(a * (gx + dx) + c * (gy + dy) + e)
                ys.append(b * (gx + dx) + d * (gy + dy) + f)
        if xs:
            found.append((min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)))
    return found


def _under_dots(svg: str) -> list[tuple[int, tuple[int, int, int]]]:
    """Each red dot's height on the page and the colour just under it (its land's), in pixels:
    the map drawn with no names."""
    import io

    from atlas_typst import to_png
    from PIL import Image

    image = Image.open(io.BytesIO(to_png(svg))).convert("RGB")
    red = {(x, y) for x in range(image.width) for y in range(image.height) if image.getpixel((x, y)) == (214, 47, 47)}
    dots = []
    while red:  # (each dot: its red pixels, joined)
        todo, dot = [red.pop()], []
        while todo:
            x, y = todo.pop()
            dot.append((x, y))
            near = [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (x + dx, y + dy) in red]
            red -= set(near)
            todo += near
        x = sum(p[0] for p in dot) // len(dot)
        bottom = max(p[1] for p in dot)
        dots.append((bottom, image.getpixel((x, bottom + 10))))  # (clear of its white ring)
    return sorted(dots)
