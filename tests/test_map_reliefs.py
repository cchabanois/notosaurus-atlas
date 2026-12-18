"""notosaurus-atlas: the reliefs at a point (peaks, volcanoes, landforms Natural Earth has no
outline for) and the names a lesson gives reliefs Natural Earth names otherwise (atlas_typst:
how a map is drawn here)."""

import json
import re

import pytest
from atlas_typst import ROOT, compile_svg, read_data
from map_helpers import _atlas_folder, _labels

PEAK, VOLCANO = "#6b4a1f", "#c8381e"  # (a peak's ▲, a volcano's: draw-marks')


def _peak_marks(svg: str, colour: str) -> int:
    """How many peaks' marks of a colour the map draws (a ▲ outlined in white)."""
    return len(re.findall(rf'<path fill="{colour}"[^>]*stroke="#ffffff"', svg))


@pytest.mark.parametrize(
    "names",
    [
        ("mont Blanc", "Mont-Blanc", "Mont Blanc", "Monte Bianco"),
        ("Everest", "mont Everest", "Mount Everest"),
        ("Kilimandjaro", "Kilimanjaro", "Kilimandscharo"),
        ("Etna", "mont Etna", "Mount Etna", "Ätna", "Monte Etna"),
        ("Vésuve", "Vesuvius", "Mount Vesuvius", "Vesuv", "Vesubio", "Vesúvio"),
        ("Stromboli", "Mount Stromboli"),
        ("puy de Dôme", "Puy de Dôme"),
    ],
)
def test_a_peak_by_its_name_in_every_language(names):
    """A peak by its names in the page's languages, with its word for mountain or without
    (Natural Earth's "Monte Etna", a lesson's « Etna », « mont Everest »): one map. Every one
    was refused ("no relief called"); Vesuvius and Stromboli are PEAKS' (Natural Earth holds
    Vesuvius without its Wikidata item, lacks Stromboli)."""
    maps = {compile_svg(f'#map(reliefs: ("{n}",), labels: false)') for n in names}
    assert len(maps) == 1


def test_a_peak_is_a_triangle_a_volcano_a_red_one_cut():
    """A peak is drawn as a brown ▲ at its point, its name beside it; a volcano (Wikidata's:
    Etna, Vesuvius, Kilimanjaro) red; never a tinted area (a peak has no outline)."""
    peak = compile_svg('#map(countries: "France", reliefs: ("mont Blanc",))')
    assert _peak_marks(peak, PEAK) == 1 and _peak_marks(peak, VOLCANO) == 0
    volcanoes = compile_svg('#map(countries: "Italy", reliefs: ("Etna", "Vésuve"))')
    assert _peak_marks(volcanoes, VOLCANO) == 2 and _peak_marks(volcanoes, PEAK) == 0
    assert len(_labels(volcanoes)) == 2
    # (a volcano's ▲ has its top cut: four sides, a peak's three; its path's sides, then closed)
    sides = lambda svg, colour: len(  # noqa: E731
        re.findall(r"[hvl]", re.search(rf'<path fill="{colour}"[^>]*d="M 0 0m [-\d. ]+([^"]+)"', svg).group(1))
    )
    assert sides(volcanoes, VOLCANO) == 3 and sides(peak, PEAK) == 2


def test_a_peaks_name_is_written_in_the_documents_language():
    """A peak asked by its name in another language is written in the document's (Wikidata's
    labels before Natural Earth's: « Kilimandjaro », « Etna »)."""
    french = '#set text(lang: "fr")\n#map(countries: "{}", reliefs: ("{}",))'
    assert compile_svg(french.format("Italy", "Mount Etna")) == compile_svg(french.format("Italy", "Etna"))
    assert compile_svg(french.format("Tanzania", "Kilimanjaro")) == compile_svg(
        french.format("Tanzania", "Kilimandjaro")
    )


@pytest.mark.parametrize(
    ("country", "landform"),
    [
        ("France", "Massif armoricain"),
        ("France", "Bassin parisien"),
        ("France", "Bassin aquitain"),
        ("France", "Camargue"),
        ("France", "Cotentin"),
        ("Italy", "plaine du Pô"),
    ],
)
def test_a_landform_with_no_outline_is_named_at_its_place(country, landform):
    """A landform Natural Earth draws no outline for (the Paris Basin, the Po Valley): its name
    alone at its point (Wikidata's), no tint and no mark; it was refused."""
    alone = compile_svg(f'#map(countries: "{country}")')
    named = compile_svg(f'#map(countries: "{country}", reliefs: ("{landform}",))')
    assert len(_labels(named)) == len(_labels(alone)) + 1
    assert _peak_marks(named, PEAK) == _peak_marks(named, VOLCANO) == 0
    # (no tint: the map's shapes the same, the name's letters aside)
    shapes = lambda svg: re.findall(r'<path fill="(#[0-9a-f]{6})"[^>]*fill-opacity', svg)  # noqa: E731
    assert shapes(named) == shapes(alone)


@pytest.mark.parametrize(
    "names",
    [
        ("Amazonie", "Amazonia", "Amazônia", "bassin amazonien", "Amazon basin"),
        ("Grand Rift", "Great Rift Valley", "Ostafrikanischer Graben", "vallée du Grand Rift", "Rift Valley"),
    ],
)
def test_a_relief_by_the_name_a_lesson_gives_it(names):
    """Natural Earth's "AMAZON BASIN" and "GREAT RIFT VALLEY" by the names a lesson gives them
    (RELIEF_NAMES: « Amazonie », « Grand Rift »): one map; they were refused."""
    maps = {compile_svg(f'#map(reliefs: ("{n}",), labels: false)') for n in names}
    assert len(maps) == 1


def test_the_aral_sea_by_its_name_both_its_lakes():
    """« mer d'Aral »: Natural Earth's two lakes (North and South Aral Sea), one water; it was
    refused (its names: « Grande Aral », « Petite mer d'Aral »)."""
    maps = {compile_svg(f'#map(waters: ("{n}",), labels: false)') for n in ("mer d'Aral", "Aral Sea", "Aralsee")}
    assert len(maps) == 1
    folder, _ = _atlas_folder()
    parts = [w for w in read_data(folder / "waters.cbor") if "mer d aral" in w["k"]]
    assert len(parts) == 2


def test_the_relief_points_kept_as_listed():
    """tools/atlas-reliefs.json (what Wikidata gave, kept) holds tools/atlas.py's PEAKS and
    LANDFORMS, in their order, each with its item, names and point; and each peak's item, its
    names and whether it is a volcano: in the archive, each a point, its kind told."""
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    import atlas_nature

    kept = json.loads(atlas_nature.POINTS_FILE.read_text(encoding="utf-8"))
    listed = atlas_nature.PEAKS + atlas_nature.LANDFORMS
    assert [p["title"] for p in kept["places"]] == [title for title, _ in listed]
    assert all(p["q"] and p["n"] and len(p["xy"]) == 2 for p in kept["places"])
    assert all(isinstance(f["v"], bool) for f in kept["items"].values())
    folder, _ = _atlas_folder()
    points = [r for r in read_data(folder / "reliefs.cbor") if not r["r"]]
    kinds = {r["c"] for r in points}
    assert kinds == {"peak", "volcano", "landform"}
    assert sum(r["c"] == "landform" for r in points) == len(atlas_nature.LANDFORMS)
    assert all(r["b"][:2] == r["b"][2:] == r["at"][0] for r in points)
