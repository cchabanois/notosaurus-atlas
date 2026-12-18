"""notosaurus-atlas: a lenient map (`lenient: true`) leaves out what the atlas lacks (a name, a
color, a key, an icon word) instead of stopping, draws the rest, and says each in its metadata
<notosaurus-atlas-left-out> (atlas_typst: how a map is drawn here)."""

import json
import tempfile
from pathlib import Path

import pytest
import typst
from atlas_typst import FONTS, PACKAGE_CACHE, PAST, PRESENT, Refused, compile_svg, packages, preamble


def _left_out(body: str, past: bool = False) -> list[list[dict]]:
    """What `typst query` finds of the document's <notosaurus-atlas-left-out>: each map's list."""
    with tempfile.TemporaryDirectory(prefix="notosaurus-atlas-lenient-") as tmp:
        path = Path(tmp) / "map.typ"
        path.write_text(preamble(PAST if past else PRESENT) + body.strip() + "\n", encoding="utf-8")
        found = typst.query(
            path,
            "<notosaurus-atlas-left-out>",
            field="value",
            root=tmp,
            package_path=str(packages()),
            package_cache_path=str(PACKAGE_CACHE),
            font_paths=[str(FONTS)],
            ignore_system_fonts=True,
        )
    return json.loads(found)


def _lenient(body: str) -> str:
    """A map's body (`#map(…)`) made lenient."""
    assert body.endswith(")")
    return body[:-1] + ", lenient: true)"


# Each: a map with one thing the atlas lacks, the same map without it, what is left out (its kind
# and its name)
UNKNOWN = [
    ('#map(countries: ("France", "Atlantide"))', '#map(countries: ("France",))', "country", "Atlantide"),
    (
        '#map(countries: ("France",), cities: ("Paris", "Xyzville"))',
        '#map(countries: ("France",), cities: ("Paris",))',
        "city",
        "Xyzville",
    ),
    (
        '#map(countries: ("France",), cities: ("Paris", "Sydney"))',
        '#map(countries: ("France",), cities: ("Paris",))',
        "city",
        "Sydney",
    ),
    (
        '#map(countries: ("France",), regions: ("Bretagne", "Fooland"))',
        '#map(countries: ("France",), regions: ("Bretagne",))',
        "region",
        "Fooland",
    ),
    (
        '#map(countries: ("France",), rivers: ("Loire", "Fleuvebidon"))',
        '#map(countries: ("France",), rivers: ("Loire",))',
        "river",
        "Fleuvebidon",
    ),
    (
        '#map(groups: ((legend: "A", countries: ("France", "Atlantide")),))',
        '#map(groups: ((legend: "A", countries: ("France",)),))',
        "country",
        "Atlantide",
    ),
    (
        '#map(routes: ((legend: "R", places: ("Lisbonne", "Nulleport", "Goa")),))',
        '#map(routes: ((legend: "R", places: ("Lisbonne", "Goa")),))',
        "place",
        "Nulleport",
    ),
    (
        '#map(groups: ((legend: "A", countries: ("France",), color: "mauve"),))',
        '#map(groups: ((legend: "A", countries: ("France",)),))',
        "color",
        "mauve",
    ),
    (
        '#map(groups: ((legend: "A", countries: ("France",), fill: red),))',
        '#map(groups: ((legend: "A", countries: ("France",)),))',
        "key",
        "fill",
    ),
    (
        '#map(countries: ("France",), points: ((at: "Lyon", icon: "spaceport", legend: "Base"),))',
        '#map(countries: ("France",), points: ((at: "Lyon"),))',
        "icon",
        "spaceport",
    ),
    ('#map(countries: ("Espagne",), frame: "Narnia")', '#map(countries: ("Espagne",))', "frame", "Narnia"),
    (
        '#map(countries: ("France",), cities: ("Paris", "Lyon"), zoom: "Lille")',
        '#map(countries: ("France",), cities: ("Paris", "Lyon"))',
        "zoom",
        "Lille",
    ),
]


@pytest.mark.parametrize(("unknown", "known", "kind", "name"), UNKNOWN)
def test_a_lenient_map_leaves_out_what_the_atlas_lacks_and_draws_the_rest(unknown, known, kind, name):
    """Lenient, the map draws what it would without the thing it lacks, said in its metadata with
    the message the strict map stops on (that one unchanged)."""
    with pytest.raises(Refused) as refused:
        compile_svg(unknown)
    assert compile_svg(_lenient(unknown)) == compile_svg(known)
    ((left,),) = _left_out(_lenient(unknown))
    assert (left["kind"], left["name"]) == (kind, name)
    assert left["said"] and left["said"] in str(refused.value)


def test_a_route_left_fewer_than_two_places_and_a_flow_without_an_end_are_left_out():
    """A route of one place the atlas has, a flow whose end it lacks: left out with their places,
    the rest drawn."""
    body = (
        '#map(countries: ("Portugal",), routes: ((legend: "R", places: ("Lisbonne", "Nulleport")),), '
        'flows: ((from: "Atlantis", to: "Portugal", legend: "F"),), lenient: true)'
    )
    assert compile_svg(body) == compile_svg('#map(countries: ("Portugal",))')
    ((place, route, end, flow),) = _left_out(body)
    assert [(x["kind"], x["name"]) for x in (place, route, end, flow)] == [
        ("place", "Nulleport"),
        ("route", "R"),
        ("place", "Atlantis"),
        ("flow", "F"),
    ]


def test_a_group_and_a_zone_left_with_nothing_are_left_out_and_said():
    """A group whose every country the atlas lacks, a zone the same: left out with their
    countries and said themselves, as a route left fewer than two places or a flow without an end
    is; the rest drawn."""
    body = (
        '#map(groups: ((legend: "A", countries: ("Atlantide",)), (legend: "B", countries: ("France",))), '
        'zones: ((legend: "Z", countries: ("Lémurie",)),), lenient: true)'
    )
    assert compile_svg(body) == compile_svg('#map(groups: ((legend: "B", countries: ("France",)),))')
    ((country, group, other, zone),) = _left_out(body)
    assert [(x["kind"], x["name"]) for x in (country, group, other, zone)] == [
        ("country", "Atlantide"),
        ("group", "A"),
        ("country", "Lémurie"),
        ("zone", "Z"),
    ]
    assert group["said"] == 'the group "A" holds no country nor region the atlas has'
    assert zone["said"] == 'the zone "Z" covers nothing the atlas has'


def test_a_lenient_map_lists_every_thing_left_out():
    """Each thing the atlas lacks said once where it is asked, in the map's order."""
    body = (
        '#map(countries: ("France", "Atlantide"), cities: ("Paris", "Xyzville"), rivers: ("Fleuvebidon",), '
        'points: ((at: "Gotham"),), lenient: true)'
    )
    ((*left,),) = _left_out(body)
    assert [(x["kind"], x["name"]) for x in left] == [
        ("country", "Atlantide"),
        ("city", "Xyzville"),
        ("city", "Gotham"),
        ("river", "Fleuvebidon"),
    ]
    assert all(x["said"].startswith(f'no {x["kind"]} called "{x["name"]}"') for x in left)


@pytest.mark.parametrize(
    "body",
    [
        '#map(countries: ("France", "Guadeloupe"), cities: ("Paris", "Pointe-à-Pitre"))',
        '#map(countries: ("Asie de l\'Est",))',
        '#map(countries: ("Turquie",), cities: ("Constantinople",))',
        '#map(groups: ((legend: "A", countries: ("France",), color: "blue"),), rivers: ("Loire",))',
        '#map(routes: ((legend: "R", places: ("Lisbonne", "Goa")),), points: ((at: "Lisbonne", icon: "harbor"),))',
    ],
)
def test_a_lenient_map_with_nothing_unknown_is_the_strict_one(body):
    """Nothing left out: the same drawing (a far part in its inset, a part of the world, a former
    name), its metadata an empty list."""
    assert compile_svg(_lenient(body)) == compile_svg(body)
    assert _left_out(_lenient(body)) == [[]]


def test_a_lenient_map_of_a_past_year_keeps_its_states():
    """A past year's state (Austria-Hungary in 1914) is never left out; one of no year is."""
    body = '#map(countries: ("Autriche-Hongrie", "Bidonie"), year: 1914, lenient: true)'
    ((left,),) = _left_out(body, past=True)
    assert (left["kind"], left["name"]) == ("country", "Bidonie")
    assert left["said"].startswith('no state called "Bidonie" in 1914')


def test_a_strict_map_carries_no_metadata():
    assert _left_out('#map(countries: ("France",))') == []


def test_lenient_is_a_boolean():
    with pytest.raises(Refused, match=r"lenient is true"):
        compile_svg('#map(countries: ("France",), lenient: "yes")')


def test_what_is_no_name_still_stops_a_lenient_map():
    """A mistake of form, not a name the atlas lacks, stops the map as ever."""
    with pytest.raises(Refused, match=r"passes fewer than two places: its start and its end"):
        compile_svg('#map(routes: ((legend: "R", places: ("Lisbonne",)),), lenient: true)')
    with pytest.raises(Refused, match=r"at most 10 groups"):
        compile_svg("#map(groups: (" + '(legend: "A", countries: ("France",)),' * 11 + "), lenient: true)")
