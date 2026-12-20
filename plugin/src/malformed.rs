//! Input Typst should never send, refused with a message naming what is wrong: never a panic
//! (in WebAssembly a trap, Typst saying nothing of why), never a length read as a reservation
//! (a corrupt one aborting), never a silent answer; the same on the machine as in WebAssembly
//! (a `usize` of 32 bits there: a length or an index of 2^32 or more refused, never cut short)

use crate::{BUG, arced, nearest, paged, project, rings, shapes, sizes};

/// A CBOR value, as Typst's cbor.encode writes it (floats in f64)
enum C {
    N(f64),
    I(u64),
    /// (a negative integer: -1 - n)
    Neg(u64),
    T(&'static str),
    A(Vec<C>),
    M(Vec<(&'static str, C)>),
    B(bool),
    Null,
}

fn head(out: &mut Vec<u8>, major: u8, n: u64) {
    out.push(major << 5 | 27);
    out.extend(n.to_be_bytes());
}

fn enc(v: &C) -> Vec<u8> {
    let mut out = Vec::new();
    put(&mut out, v);
    out
}

fn put(out: &mut Vec<u8>, v: &C) {
    match v {
        C::N(x) => {
            out.push(0xfb);
            out.extend(x.to_bits().to_be_bytes());
        }
        C::I(n) => head(out, 0, *n),
        C::Neg(n) => head(out, 1, *n),
        C::T(t) => {
            head(out, 3, t.len() as u64);
            out.extend(t.as_bytes());
        }
        C::A(a) => {
            head(out, 4, a.len() as u64);
            a.iter().for_each(|v| put(out, v));
        }
        C::M(m) => {
            head(out, 5, m.len() as u64);
            for (k, v) in m {
                put(out, &C::T(k));
                put(out, v);
            }
        }
        C::B(b) => out.push(if *b { 0xf5 } else { 0xf4 }),
        C::Null => out.push(0xf6),
    }
}

/// An array's head of a length no input holds, the longest read (even: a ring by delta's),
/// nothing after it
const HUGE: [u8; 5] = [0x9a, 0xff, 0xff, 0xff, 0xfe];

/// An equirectangular map of the world, its page a point a degree; `more` the keys changed
fn config(more: Vec<(&'static str, C)>) -> Vec<u8> {
    let consts = [
        "rad", "deg", "big", "n", "c", "r0", "middle", "lon0", "sin1", "cos1", "a1", "a2", "a3", "a4", "mm",
    ];
    let mut m: Vec<(&'static str, C)> = vec![
        ("plane", C::B(false)),
        ("projection", C::T("equirectangular")),
        ("sign", C::N(1.0)),
        ("s", C::N(1.0)),
        ("consts", C::M(consts.iter().map(|&k| (k, C::N(0.0))).collect())),
        ("k", C::N(1.0)),
        ("x0", C::N(-180.0)),
        ("y0", C::N(90.0)),
        ("unit", C::N(127.0)),
        ("step", C::N(1.0)),
        ("left", C::N(-180.0)),
        ("right", C::N(180.0)),
        ("bottom", C::N(-90.0)),
        ("top", C::N(90.0)),
        ("fx0", C::N(-180.0)),
        ("fx1", C::N(180.0)),
        ("fy0", C::N(-90.0)),
        ("fy1", C::N(90.0)),
        ("spans", C::A(vec![C::N(0.0)])),
        ("full", C::N(360.0)),
        ("edge", C::N(180.0)),
        ("before-cell", C::N(0.5)),
    ];
    for (k, v) in more {
        m.retain(|(key, _)| *key != k);
        m.push((k, v));
    }
    enc(&C::M(m))
}

fn pt(x: f64, y: f64) -> C {
    C::A(vec![C::N(x), C::N(y)])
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
        shapes(&config(vec![]), &enc(&no_ring)),
        "shapes: a shape without a box has no points",
    );
    let empty_ring = C::A(vec![C::M(vec![
        ("b", C::Null),
        ("r", C::A(vec![C::A(vec![]), square()])),
    ])]);
    refused(
        shapes(&config(vec![]), &enc(&empty_ring)),
        "shapes: a shape without a box has no points",
    );
    // (with its box, no ring: nothing drawn, as Typst drew it)
    let boxed = C::A(vec![C::M(vec![
        ("b", C::A(vec![C::N(0.0), C::N(0.0), C::N(1.0), C::N(1.0)])),
        ("r", C::A(vec![])),
    ])]);
    assert_eq!(shapes(&config(vec![]), &enc(&boxed)).unwrap(), b"((),)");
}

#[test]
fn a_shape_on_the_page_needs_spans() {
    let items = enc(&C::A(vec![C::M(vec![("p", square()), ("d", C::N(0.0))])]));
    refused(
        paged(&config(vec![("spans", C::A(vec![]))]), &items),
        "paged: config: no spans",
    );
    refused(
        paged(&config(vec![("spans", C::N(0.0))]), &items),
        "paged: config: spans is a list of numbers",
    );
}

#[test]
fn a_corrupt_length_is_no_reservation() {
    let config = config(vec![]);
    // (points: a ring by delta, points one by one; a layer's items)
    let by_delta = [&HUGE[..], &[0x00]].concat();
    let one_by_one = [&HUGE[..], &[0x82]].concat();
    let items = enc(&C::A(vec![C::M(vec![("p", C::Null)])]));
    for points in [&by_delta, &one_by_one] {
        let item = [&items[..items.len() - 1], &points[..]].concat();
        refused(paged(&config, &item), "cbor: cut short");
    }
    refused(rings(&config, &HUGE), "cbor: cut short");
    // (nearest's places, a place's keys)
    refused(nearest(b"x", &HUGE), "cbor: cut short");
    refused(nearest(b"x", &[&[0x81][..], &HUGE].concat()), "cbor: cut short");
    // (arced's places, a place's rings; the arcs the last arc they hold asks for)
    refused(arced(&enc(&C::A(vec![])), &HUGE), "cbor: cut short");
    refused(
        arced(&enc(&C::A(vec![])), &[&[0x81][..], &HUGE].concat()),
        "cbor: cut short",
    );
    let far = enc(&C::A(vec![C::A(vec![C::A(vec![C::I(0xffff_fffd)])])]));
    refused(arced(&HUGE, &far), "cbor: cut short");
}

#[test]
fn arced_reads_what_it_is_told() {
    // (two places, the second's rings cut short: refused, never the places its reservation held)
    let items = [0x82, 0x80];
    refused(arced(&enc(&C::A(vec![])), &items), "cbor: cut short");
    // (an arc by delta of an odd length: its last number no point)
    let arcs = enc(&C::A(vec![C::A(vec![C::I(1), C::I(2), C::I(3)])]));
    let items = enc(&C::A(vec![C::A(vec![C::A(vec![C::I(0)])])]));
    refused(arced(&arcs, &items), "arced: an arc by delta is (dx, dy, ...)");
    // (an arc the arcs lack: named by its own index)
    let three = enc(&C::A(vec![C::A(vec![]), C::A(vec![]), C::A(vec![])]));
    let named = |i: C| enc(&C::A(vec![C::A(vec![C::A(vec![C::I(0), i])])]));
    refused(
        arced(&three, &named(C::I(3))),
        "arced: no arc 3: the arcs given are 0 to 2",
    );
    refused(
        arced(&three, &named(C::Neg(3))),
        "arced: no arc 3: the arcs given are 0 to 2",
    );
    assert!(arced(&three, &named(C::Neg(2))).is_ok());
    refused(
        arced(&enc(&C::A(vec![])), &named(C::I(0))),
        "arced: no arc 0: no arcs given",
    );
}

#[test]
fn a_projection_is_one_of_the_plugin() {
    let items = enc(&C::A(vec![C::M(vec![("p", square()), ("d", C::N(0.0))])]));
    let config = config(vec![("plane", C::B(true)), ("projection", C::T("mercator"))]);
    refused(
        paged(&config, &items),
        "config: no projection mercator on a plane (equal-earth, albers, lambert, azimuthal)",
    );
    refused(
        paged(&self::config(vec![("projection", C::N(1.0))]), &items),
        "paged: config: projection is a name",
    );
    refused(
        paged(&self::config(vec![("consts", C::A(vec![]))]), &items),
        "paged: config: consts is a dictionary, the projection's constants",
    );
}

#[test]
fn an_antipode_is_a_point_or_none() {
    let items = enc(&C::A(vec![C::M(vec![("p", square()), ("d", C::N(0.0))])]));
    for wrong in [C::A(vec![C::N(1.0)]), C::A(vec![C::N(1.0), C::T("2")]), C::T("north")] {
        refused(
            paged(&config(vec![("antipode", wrong)]), &items),
            "config: antipode is (x, y) or none",
        );
    }
    for right in [C::Null, pt(1.0, 2.0)] {
        assert!(paged(&config(vec![("antipode", right)]), &items).is_ok());
    }
}

#[test]
fn a_number_not_finite_is_refused() {
    let items = |x: f64| enc(&C::A(vec![C::M(vec![("p", C::A(vec![pt(x, 0.0)])), ("d", C::N(0.0))])]));
    refused(paged(&config(vec![]), &items(f64::NAN)), "paged: a number not finite");
    refused(
        paged(&config(vec![]), &items(f64::INFINITY)),
        "paged: a number not finite",
    );
    let ring = C::A(vec![C::A(vec![pt(f64::NEG_INFINITY, 0.0), pt(0.0, 1.0)])]);
    refused(sizes(&enc(&ring)), "sizes: a number not finite");
    assert_eq!(paged(&config(vec![]), &items(1.0)).unwrap(), b"(((22987*r,11430*r),),)");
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
        ("paged", paged(&config, &[0x60])),
        ("shapes", shapes(&config, &[0x60])),
        ("project", project(&config, &[0x60])),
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
    let arcs = enc(&C::A(vec![C::A(vec![])]));
    let items = enc(&C::A(vec![C::A(vec![C::A(vec![C::Neg(i64::MAX as u64)])])]));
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
    let config = config(vec![]);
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
    let arcs = enc(&C::A(vec![C::A(vec![C::I(1), C::I(1)])]));
    let items = enc(&C::A(vec![C::A(vec![C::A(vec![C::I(1 << 32)])])]));
    refused(
        arced(&arcs, &items),
        "arced: no arc 4294967296: the arcs given are 0 to 0",
    );
}

/// A CBOR integer beyond Typst's (64 bits, signed): refused, never wrapped round (2^64 - 1 read
/// as -1, -2^64 as 0)
#[test]
fn a_whole_number_beyond_64_bits_is_refused() {
    for beyond in [C::I(u64::MAX), C::I(1 << 63), C::Neg(1 << 63), C::Neg(u64::MAX)] {
        let ring = enc(&C::A(vec![C::A(vec![C::I(0), C::I(0), C::I(0), beyond])]));
        refused(sizes(&ring), "sizes: cbor: a whole number beyond 64 bits");
    }
    // (the least and the most of 64 bits: read)
    let edge = enc(&C::A(vec![C::A(vec![C::I(i64::MAX as u64), C::Neg(i64::MAX as u64)])]));
    assert!(sizes(&edge).is_ok());
    // (arced's whole numbers: an arc's)
    let arcs = enc(&C::A(vec![C::A(vec![C::I(u64::MAX), C::I(0)])]));
    let items = enc(&C::A(vec![C::A(vec![C::A(vec![C::I(0)])])]));
    refused(arced(&arcs, &items), "arced: cbor: a whole number beyond 64 bits");
}

/// The arcs' sums and the rings' differences beyond 64 bits: refused, never wrapped round (in
/// tests a panic)
#[test]
fn arcs_beyond_64_bits_are_refused() {
    let big = i64::MAX as u64;
    let arcs = enc(&C::A(vec![C::A(vec![C::I(big), C::I(0), C::I(1), C::I(0)])]));
    let items = enc(&C::A(vec![C::A(vec![C::A(vec![C::I(0)])])]));
    refused(arced(&arcs, &items), "arced: a point of the arcs beyond 64 bits");
    // (arc 0 at -2^62, arc 2 at 2^62, arc 1 between: a ring of arcs 0 and 2 jumps 2^63)
    let a = 1u64 << 62;
    let arcs = enc(&C::A(vec![
        C::A(vec![C::Neg(a - 1), C::I(0), C::I(0), C::I(1)]),
        C::A(vec![C::I(a), C::I(0)]),
        C::A(vec![C::I(a), C::I(0), C::I(0), C::I(1), C::I(0), C::I(1)]),
    ]));
    let items = enc(&C::A(vec![C::A(vec![C::A(vec![C::I(0), C::I(2)])])]));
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
    let items = enc(&C::A(vec![]));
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
    let items = enc(&C::A(vec![C::M(vec![("p", square()), ("d", C::N(1.0))])]));
    for s in [-1.0, f64::NAN, f64::INFINITY, 0.0] {
        refused(
            paged(&config(vec![("s", C::N(s))]), &items),
            "paged: config: s is the atlas's units a degree, a number more than 0",
        );
    }
    assert!(paged(&config(vec![]), &items).is_ok());
}

/// A side cut every degree longer than ten turns of the world (a point beyond it, or not
/// finite, or a scale too small): refused, never cut into more points than memory holds
#[test]
fn a_side_beyond_the_world_is_refused() {
    let line = |x: f64, s: f64| {
        (
            config(vec![("s", C::N(s))]),
            enc(&C::A(vec![C::M(vec![
                ("p", C::A(vec![pt(0.0, 0.0), pt(x, 0.0)])),
                ("d", C::N(2.0)),
            ])])),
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
    let points = enc(&C::A(vec![pt(f64::NAN, 0.0)]));
    refused(project(&config(vec![]), &points), "project: a number not finite");
    assert!(project(&config(vec![]), &enc(&C::A(vec![pt(1.0, 2.0)]))).is_ok());
}
