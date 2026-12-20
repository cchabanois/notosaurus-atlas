//! Input Typst should never send, refused with a message naming what is wrong: never a panic
//! (in WebAssembly a trap, Typst saying nothing of why), never a length read as a reservation
//! (a corrupt one aborting), never a silent answer; the same on the machine as in WebAssembly
//! (a `usize` of 32 bits there: a length or an index of 2^32 or more refused, never cut short)

use crate::map::{PLANES, Plane, Projection};
use crate::testing::{self, C, projection};
use crate::{BUG, arced, inside, lines, nearest, paged, places, project, rings, shapes, sizes, spots_on_land, ways};

/// An array's head of a length no input holds, the longest read (even: a ring by delta's),
/// nothing after it
const HUGE: [u8; 5] = [0x9a, 0xff, 0xff, 0xff, 0xfe];

/// An equirectangular map of the world, its page a point a degree
fn world() -> Projection {
    Projection {
        s: 1.0,
        ..projection(Plane::Flat, 1.0, -90.0, 90.0, 0.0, 0.0)
    }
}

/// Its config of the projection alone (`project`'s); `more` the settings changed
/// (`testing::config_of`'s)
fn plane(more: Vec<(&'static str, C)>) -> Vec<u8> {
    testing::config_of(&world(), 1, more)
}

/// Its config of the projection and the page (`paged`'s, `inside`'s)
fn page(more: Vec<(&'static str, C)>) -> Vec<u8> {
    testing::config_of(&world(), 2, more)
}

/// Its config of all three levels (the other calls')
fn config(more: Vec<(&'static str, C)>) -> Vec<u8> {
    testing::config(&world(), more)
}

fn pt(x: f64, y: f64) -> C {
    C::A(vec![C::F(x), C::F(y)])
}

fn square() -> C {
    C::A(vec![pt(0.0, 0.0), pt(10.0, 0.0), pt(10.0, 10.0), pt(0.0, 10.0)])
}

fn refused(answer: Result<Vec<u8>, String>, says: &str) {
    match answer {
        Ok(out) => panic!("answered {}", String::from_utf8_lossy(&out)),
        Err(e) => assert!(e.contains(says), "refused with {e:?}, not {says:?}"),
    }
}

#[test]
fn a_shape_without_a_box_needs_points() {
    let no_ring = C::A(vec![C::M(vec![("b", C::Null), ("r", C::A(vec![]))])]);
    refused(
        shapes(&config(vec![]), &no_ring.bytes()),
        "shapes: a shape without a box has no points",
    );
    let empty_ring = C::A(vec![C::M(vec![
        ("b", C::Null),
        ("r", C::A(vec![C::A(vec![]), square()])),
    ])]);
    refused(
        shapes(&config(vec![]), &empty_ring.bytes()),
        "shapes: a shape without a box has no points",
    );
    // (with its box, no ring: nothing drawn, as Typst drew it)
    let boxed = C::A(vec![C::M(vec![
        ("b", C::A(vec![C::F(0.0), C::F(0.0), C::F(1.0), C::F(1.0)])),
        ("r", C::A(vec![])),
    ])]);
    assert_eq!(shapes(&config(vec![]), &boxed.bytes()).unwrap(), b"((),)");
}

#[test]
fn a_shape_on_the_page_needs_spans() {
    let items = C::A(vec![C::M(vec![("p", square()), ("densify", C::Null)])]).bytes();
    refused(
        paged(&page(vec![("page.spans", C::A(vec![]))]), &items),
        "paged: config: page: spans is a list of numbers",
    );
    refused(
        paged(&page(vec![("page.spans", C::F(0.0))]), &items),
        "paged: config: page: spans is a list of numbers",
    );
}

#[test]
fn a_corrupt_length_is_no_reservation() {
    // (points: a ring by delta, points one by one; a layer's items)
    let huge = |more: u8| C::Raw([&HUGE[..], &[more]].concat());
    for points in [huge(0x00), huge(0x82)] {
        let item = C::A(vec![C::M(vec![("p", points)])]).bytes();
        refused(paged(&page(vec![]), &item), "cbor: cut short");
    }
    refused(rings(&config(vec![]), &HUGE), "cbor: cut short");
    // (nearest's places, a place's keys)
    let in_one = C::A(vec![C::Raw(HUGE.to_vec())]).bytes();
    refused(nearest(b"x", &HUGE), "cbor: cut short");
    refused(nearest(b"x", &in_one), "cbor: cut short");
    // (arced's places, a place's rings; the arcs the last arc they hold asks for)
    refused(arced(&C::A(vec![]).bytes(), &HUGE), "cbor: cut short");
    refused(arced(&C::A(vec![]).bytes(), &in_one), "cbor: cut short");
    let far = C::A(vec![C::A(vec![C::A(vec![C::I(0xffff_fffd)])])]).bytes();
    refused(arced(&HUGE, &far), "cbor: cut short");
}

#[test]
fn arced_reads_what_it_is_told() {
    // (two places, the second's rings cut short: refused, never the places its reservation held)
    let items = [0x82, 0x80];
    refused(arced(&C::A(vec![]).bytes(), &items), "cbor: cut short");
    // (an arc by delta of an odd length: its last number no point)
    let arcs = C::A(vec![C::A(vec![C::I(1), C::I(2), C::I(3)])]).bytes();
    let items = C::A(vec![C::A(vec![C::A(vec![C::I(0)])])]).bytes();
    refused(arced(&arcs, &items), "arced: an arc by delta is (dx, dy, ...)");
    // (an arc the arcs lack: named by its own index)
    let three = C::A(vec![C::A(vec![]), C::A(vec![]), C::A(vec![])]).bytes();
    let named = |i: C| C::A(vec![C::A(vec![C::A(vec![C::I(0), i])])]).bytes();
    refused(
        arced(&three, &named(C::I(3))),
        "arced: no arc 3: the arcs given are 0 to 2",
    );
    refused(
        arced(&three, &named(C::I(!3))),
        "arced: no arc 3: the arcs given are 0 to 2",
    );
    assert!(arced(&three, &named(C::I(!2))).is_ok());
    refused(
        arced(&C::A(vec![]).bytes(), &named(C::I(0))),
        "arced: no arc 0: no arcs given",
    );
}

#[test]
fn a_projection_is_one_of_the_plugin() {
    let items = C::A(vec![C::M(vec![("p", square()), ("densify", C::Null)])]).bytes();
    refused(
        paged(&page(vec![("projection.name", C::T("mercator"))]), &items),
        "paged: config: projection: no projection mercator (equirectangular, equal-earth, albers, lambert, azimuthal)",
    );
    refused(
        paged(&page(vec![("projection.name", C::F(1.0))]), &items),
        "paged: config: projection: name is a projection's name",
    );
}

/// Each projection Typst picks (frame.typ's pick-projection: read.typ's `projection` asked, or
/// auto) is one the plugin reads, on its own plane
#[test]
fn every_projection_typst_picks_is_read() {
    let typst = ["equirectangular", "equal-earth", "albers", "lambert", "azimuthal"];
    assert_eq!(PLANES.map(|(name, _)| name), typst);
    for (name, plane) in PLANES {
        let config = testing::config(&projection(plane, 1.0, 30.0, 60.0, 45.0, 10.0), vec![]);
        let map = crate::map::Map::<crate::map::Clip>::read(&config).unwrap_or_else(|e| panic!("{name}: {e}"));
        assert!(map.projection.plane == plane, "{name}");
        assert_eq!(testing::name(plane), name);
    }
}

#[test]
fn an_antipode_is_a_point_or_none() {
    let items = C::A(vec![C::M(vec![
        ("p", square()),
        ("b", C::Null),
        ("g", C::Null),
        ("l", C::F(0.0)),
    ])])
    .bytes();
    for wrong in [C::A(vec![C::F(1.0)]), C::A(vec![C::F(1.0), C::T("2")]), C::T("north")] {
        refused(
            rings(&config(vec![("clip.antipode", wrong)]), &items),
            "rings: config: clip: antipode is (x, y) or none",
        );
    }
    for right in [C::Null, pt(1.0, 2.0)] {
        assert!(rings(&config(vec![("clip.antipode", right)]), &items).is_ok());
    }
}

/// Each level's every setting: one missing refused, named, never taken for 0 or false; one the
/// level lacks refused too, named; a level missing, or one the call doesn't read, the same
#[test]
fn a_setting_missing_or_unknown_is_refused() {
    let items = C::A(vec![]).bytes();
    let none = || C::Raw(vec![]);
    for (level, settings) in testing::levels(&world()) {
        for (key, _) in settings {
            let path: &'static str = format!("{level}.{key}").leak();
            let says = format!("rings: config: {level}: no {key} {BUG}");
            assert_eq!(rings(&config(vec![(path, none())]), &items).err().unwrap(), says);
        }
        let path: &'static str = format!("{level}.extra").leak();
        let says = format!("rings: config: {level}: unknown key extra {BUG}");
        assert_eq!(rings(&config(vec![(path, C::F(0.0))]), &items).err().unwrap(), says);
    }
    // (each call its levels: project the projection, paged and inside the page too, the rest the
    // clip too; a level missing, or one more, refused)
    let points = C::A(vec![pt(1.0, 2.0)]).bytes();
    refused(project(&page(vec![]), &points), "project: config: unknown key page");
    refused(paged(&plane(vec![]), &items), "paged: config: no page");
    refused(paged(&config(vec![]), &items), "paged: config: unknown key clip");
    refused(inside(&config(vec![]), &points), "inside: config: unknown key clip");
    refused(inside(&plane(vec![]), &points), "inside: config: no page");
    for (call, answer) in [
        ("rings", rings(&page(vec![]), &items)),
        ("lines", lines(&page(vec![]), &items)),
        ("ways", ways(&page(vec![]), &items)),
        ("shapes", shapes(&page(vec![]), &items)),
        ("places", places(&page(vec![]), &items)),
        ("spots_on_land", spots_on_land(&page(vec![]), &items, &items)),
    ] {
        refused(answer, &format!("{call}: config: no clip"));
    }
    // (all read: answered)
    assert!(project(&plane(vec![]), &points).is_ok());
    assert!(paged(&page(vec![]), &items).is_ok());
    assert!(inside(&page(vec![]), &points).is_ok());
    assert!(rings(&config(vec![]), &items).is_ok());
}

#[test]
fn a_number_not_finite_is_refused() {
    let items = |x: f64| C::A(vec![C::M(vec![("p", C::A(vec![pt(x, 0.0)])), ("densify", C::Null)])]).bytes();
    refused(paged(&page(vec![]), &items(f64::NAN)), "paged: a number not finite");
    refused(
        paged(&page(vec![]), &items(f64::INFINITY)),
        "paged: a number not finite",
    );
    let ring = C::A(vec![C::A(vec![pt(f64::NEG_INFINITY, 0.0), pt(0.0, 1.0)])]);
    refused(sizes(&ring.bytes()), "sizes: a number not finite");
    assert_eq!(paged(&page(vec![]), &items(1.0)).unwrap(), b"(((22987*r,11430*r),),)");
}

/// Every refusal names its call first, then what is wrong, then that it is a bug of the package
/// (the map's author never reaches the plugin with input of their own: the package refuses it
/// first)
#[test]
fn a_refusal_names_its_call_and_asks_for_a_report() {
    let refusal = sizes(&[0x60]).err().unwrap();
    assert_eq!(
        refusal,
        format!("sizes: cbor: an array expected, not major type 3 {BUG}")
    );
    assert!(BUG.contains("https://github.com/cchabanois/notosaurus-atlas/issues"));
    let config = config(vec![]);
    for (call, answer) in [
        ("rings", rings(&config, &[0x60])),
        ("paged", paged(&page(vec![]), &[0x60])),
        ("shapes", shapes(&config, &[0x60])),
        ("project", project(&plane(vec![]), &[0x60])),
        ("nearest", nearest(b"x", &[0x60])),
        ("arced", arced(&[0x60], &[0x80])),
    ] {
        let refusal = answer.err().unwrap();
        assert!(refusal.starts_with(&format!("{call}: cbor: ")), "{refusal}");
        assert!(refusal.ends_with(BUG) && refusal.matches(BUG).count() == 1, "{refusal}");
    }
    // (a name not UTF-8)
    refused(nearest(&[0xff], &[0x80]), "nearest: the name is not UTF-8");
}

/// An arc's index the most negative whole number: ~i64::MIN, arc i64::MAX, never negated (an
/// overflow: a panic, in WebAssembly an index wrapped round, then out of bounds)
#[test]
fn an_arc_of_the_least_index_is_named() {
    let arcs = C::A(vec![C::A(vec![])]).bytes();
    let items = C::A(vec![C::A(vec![C::A(vec![C::I(i64::MIN)])])]).bytes();
    refused(
        arced(&arcs, &items),
        &format!("arced: no arc {}: the arcs given are 0 to 0", i64::MAX),
    );
}

/// A length or an index of 2^32 or more: refused on the machine as in WebAssembly, where a
/// `usize` cast cut it to its low bits (2^32 + 1 read as 1: another item read, silently)
#[test]
fn a_length_or_an_index_of_32_bits_or_more_is_refused() {
    // (an array of 2^32 + 1 rings, one given)
    let long = [0x9b, 0, 0, 0, 1, 0, 0, 0, 1, 0x80];
    refused(
        sizes(&long),
        "sizes: cbor: a length of 4294967297, more than 4294967295",
    );
    // (a dictionary, a string)
    let config = page(vec![]);
    let map = [0xbb, 0, 0, 0, 1, 0, 0, 0, 1, 0x61, b'p', 0x80];
    refused(
        paged(&config, &[&[0x81][..], &map].concat()),
        "paged: cbor: a length of 4294967297",
    );
    let text = [0x7b, 0, 0, 0, 1, 0, 0, 0, 1];
    refused(
        paged(&config, &[&[0x81, 0xa1][..], &text].concat()),
        "paged: cbor: a length of 4294967297",
    );
    // (arc 2^32, in WebAssembly arc 0)
    let arcs = C::A(vec![C::A(vec![C::I(1), C::I(1)])]).bytes();
    let items = C::A(vec![C::A(vec![C::A(vec![C::I(1 << 32)])])]).bytes();
    refused(
        arced(&arcs, &items),
        "arced: no arc 4294967296: the arcs given are 0 to 0",
    );
}

/// A CBOR integer beyond Typst's (64 bits, signed): refused, never wrapped round (2^64 - 1 read
/// as -1, -2^64 as 0)
#[test]
fn a_whole_number_beyond_64_bits_is_refused() {
    for beyond in [C::Pos(u64::MAX), C::Pos(1 << 63), C::Neg(1 << 63), C::Neg(u64::MAX)] {
        let ring = C::A(vec![C::A(vec![C::I(0), C::I(0), C::I(0), beyond])]).bytes();
        refused(sizes(&ring), "sizes: cbor: a whole number beyond 64 bits");
    }
    // (the least and the most of 64 bits: read)
    let edge = C::A(vec![C::A(vec![C::I(i64::MAX), C::I(i64::MIN)])]).bytes();
    assert!(sizes(&edge).is_ok());
    // (arced's whole numbers: an arc's)
    let arcs = C::A(vec![C::A(vec![C::Pos(u64::MAX), C::I(0)])]).bytes();
    let items = C::A(vec![C::A(vec![C::A(vec![C::I(0)])])]).bytes();
    refused(arced(&arcs, &items), "arced: cbor: a whole number beyond 64 bits");
}

/// The arcs' sums and the rings' differences beyond 64 bits: refused, never wrapped round (in
/// tests a panic)
#[test]
fn arcs_beyond_64_bits_are_refused() {
    let big = i64::MAX;
    let arcs = C::A(vec![C::A(vec![C::I(big), C::I(0), C::I(1), C::I(0)])]).bytes();
    let items = C::A(vec![C::A(vec![C::A(vec![C::I(0)])])]).bytes();
    refused(arced(&arcs, &items), "arced: a point of the arcs beyond 64 bits");
    // (arc 0 at -2^62, arc 2 at 2^62, arc 1 between: a ring of arcs 0 and 2 jumps 2^63)
    let a = 1i64 << 62;
    let arcs = C::A(vec![
        C::A(vec![C::I(-a), C::I(0), C::I(0), C::I(1)]),
        C::A(vec![C::I(a), C::I(0)]),
        C::A(vec![C::I(a), C::I(0), C::I(0), C::I(1), C::I(0), C::I(1)]),
    ])
    .bytes();
    let items = C::A(vec![C::A(vec![C::A(vec![C::I(0), C::I(2)])])]).bytes();
    refused(
        arced(&arcs, &items),
        "arced: a point's difference to the one before beyond 64 bits",
    );
}

/// Arrays and dictionaries nested deeper than any config: refused, never read down to the
/// stack's end (an overflow: the process aborted)
#[test]
fn a_value_nested_too_deep_is_refused() {
    let deep = [vec![0x81; 1_000_000], vec![0x00]].concat();
    let items = C::A(vec![]).bytes();
    refused(
        paged(&deep, &items),
        "paged: cbor: arrays and dictionaries more than 64 deep",
    );
    // (64 deep: read, then refused as no config)
    let nested = [vec![0x81; 63], vec![0x80]].concat();
    refused(paged(&nested, &items), "paged: config: a dictionary expected");
}

/// The atlas's units a degree (`s`, every side cut by it) more than 0 and finite: else a side
/// cut in no pieces, or in endless ones (0: a loop never ending)
#[test]
fn a_scale_is_more_than_0() {
    let items = C::A(vec![C::M(vec![("p", square()), ("densify", C::T("ring"))])]).bytes();
    for s in [-1.0, f64::NAN, f64::INFINITY, 0.0] {
        refused(
            paged(&page(vec![("projection.s", C::F(s))]), &items),
            "paged: config: projection: s is the atlas's units a degree, a number more than 0",
        );
    }
    assert!(paged(&page(vec![]), &items).is_ok());
}

/// A side cut every degree longer than ten turns of the world (a point beyond it, or not
/// finite, or a scale too small): refused, never cut into more points than memory holds
#[test]
fn a_side_beyond_the_world_is_refused() {
    let line = |x: f64, s: f64| {
        (
            page(vec![("projection.s", C::F(s))]),
            C::A(vec![C::M(vec![
                ("p", C::A(vec![pt(0.0, 0.0), pt(x, 0.0)])),
                ("densify", C::T("line")),
            ])])
            .bytes(),
        )
    };
    for (x, s) in [(1e6, 1.0), (1.0, 1e-300), (f64::INFINITY, 1.0)] {
        let (config, items) = line(x, s);
        refused(paged(&config, &items), "paged: a side of more than 3600 degrees");
    }
    // (ten turns: cut)
    let (config, items) = line(3600.0, 1.0);
    assert!(paged(&config, &items).is_ok());
}

/// `project`'s answer, CBOR's floats (Typst reads NaN and infinities): a point not finite refused,
/// as the other calls' answers are
#[test]
fn a_projected_number_not_finite_is_refused() {
    let points = C::A(vec![pt(f64::NAN, 0.0)]).bytes();
    refused(project(&plane(vec![]), &points), "project: a number not finite");
    assert!(project(&plane(vec![]), &C::A(vec![pt(1.0, 2.0)]).bytes()).is_ok());
}
