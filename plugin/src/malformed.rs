//! Input Typst should never send, refused with a message naming what is wrong: never a panic
//! (in WebAssembly a trap, Typst saying nothing of why), never a length read as a reservation
//! (a corrupt one aborting), never a silent answer

use crate::{arced, nearest, paged, rings, shapes, sizes};

/// A CBOR value, as Typst's cbor.encode writes it (floats in f64)
enum C {
    N(f64),
    I(u64),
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

/// An array's head of a length no input holds (even: a ring by delta's), nothing after it
const HUGE: [u8; 9] = [0x9b, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xfe];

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
    refused(paged(&config(vec![("spans", C::A(vec![]))]), &items), "paged: no spans");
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
    // (arced's places, a place's rings; the arcs an arc of 2^62 asks for)
    refused(arced(&enc(&C::A(vec![])), &HUGE), "cbor: cut short");
    refused(
        arced(&enc(&C::A(vec![])), &[&[0x81][..], &HUGE].concat()),
        "cbor: cut short",
    );
    let far = enc(&C::A(vec![C::A(vec![C::A(vec![C::I(1 << 62)])])]));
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
}

#[test]
fn a_projection_is_one_of_the_plugin() {
    let items = enc(&C::A(vec![C::M(vec![("p", square()), ("d", C::N(0.0))])]));
    let config = config(vec![("plane", C::B(true)), ("projection", C::T("mercator"))]);
    refused(
        paged(&config, &items),
        "config: no projection mercator on a plane (equal-earth, albers, lambert, azimuthal)",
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
