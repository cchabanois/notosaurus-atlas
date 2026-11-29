"""The documentation's examples (packages/<name>/examples/, tools/docs.py): each one a document
as its reader writes it, drawn, its image the one tools/docs.py makes of it."""

import io
import re
import sys

import pytest
from atlas_typst import PAST, PRESENT, ROOT, VERSION, Refused, archive, compile_svg
from PIL import Image

sys.path.insert(0, str(ROOT / "tools"))
import docs

EXAMPLES = docs.examples()


def test_each_package_has_examples():
    assert docs.examples(PRESENT) and docs.examples(PAST)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.stem)
def test_an_example_imports_its_package_at_its_version(example):
    """The package an example's folder is, at the packages' version, as its reader imports it:
    raising the version, the examples follow."""
    package = example.parent.parent.name
    imports = re.findall(r'#import "@preview/([a-z-]+):([0-9.]+)"', example.read_text(encoding="utf-8"))
    assert imports == [(package, VERSION)], f"{example.name}: import @preview/{package}:{VERSION}"
    assert docs.title(example)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.stem)
def test_an_example_is_drawn_as_its_image_shows_it(example):
    """Every example drawn (a refusal fails); its PNG beside it, the one tools/docs.py makes:
    the same bytes on the data it was made with (the release of the packages' version), the
    same size on another's."""
    png = docs.render(example)
    committed = example.with_suffix(".png")
    assert committed.is_file(), f"no {committed.name}: python tools/docs.py images"
    own = archive(PRESENT)
    if own is not None and own.name.endswith(f"-{VERSION}.tar.gz"):
        assert committed.read_bytes() == png, f"{committed.name} is outdated: python tools/docs.py images"
    else:
        assert Image.open(committed).size == Image.open(io.BytesIO(png)).size


def test_no_image_without_its_example():
    for name in (PRESENT, PAST):
        for png in (ROOT / "packages" / name / "examples").glob("*.png"):
            assert png.with_suffix(".typ").is_file(), f"{png.name}: no example draws it"


def test_the_readmes_show_their_examples():
    """Each README's images are its package's examples' (a relative path: GitHub and Typst
    Universe show it), every one there."""
    for name in (PRESENT, PAST):
        readme = (ROOT / "packages" / name / "README.md").read_text(encoding="utf-8")
        for path in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme):
            assert (ROOT / "packages" / name / path).is_file(), f"{name}'s README: {path}"


MANUAL = (ROOT / "docs" / "manual.typ").read_text(encoding="utf-8")
REFUSALS = re.findall(r"#refusal\(`([^`]+)`, `([^`]+)`(, past: true)?\)", MANUAL)


def test_the_manual_is_compiled(tmp_path):
    """The manual compiles, every map in it drawn (a refusal fails), and imports the packages
    at their version."""
    imports = re.findall(r'#import "@preview/([a-z-]+):([0-9.]+)"', MANUAL.split("\n= ")[0])
    assert imports == [(PRESENT, VERSION), (PAST, VERSION)]
    docs.manual(tmp_path / "manual.pdf")
    assert (tmp_path / "manual.pdf").read_bytes().startswith(b"%PDF")


def test_the_manual_quotes_the_refusals_as_the_map_says_them():
    """Each refusal the manual shows is the map's own message for its code."""
    assert len(REFUSALS) >= 10
    for code, message, past in REFUSALS:
        with pytest.raises(Refused) as refused:
            compile_svg(code, past=bool(past))
        assert message in str(refused.value), code
