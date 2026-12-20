//! The tests' own: projections and maps as frame.typ's plane-of and map-projection make them, CBOR
//! as Typst's cbor.encode writes it, and the snapshots' check (exact bits)

use crate::P;
use crate::calc::{max2, pow_int};
use crate::map::{Map, Plane, Projection};

/// A degree of the atlas: the tests' scale (atlas units a degree)
pub(crate) const S: f64 = 100.0;

/// plane-of's constants for a projection (`lat0`, `lat1` the frame's latitudes, `middle` its
/// middle one, `lon0` its middle meridian, degrees), as frame.typ works them out
pub(crate) fn projection(plane: Plane, sign: f64, lat0: f64, lat1: f64, middle: f64, lon0: f64) -> Projection {
    let s = S;
    let rad = std::f64::consts::PI / 180.0;
    let (p1, p2) = (lat0 + (lat1 - lat0) / 6.0, lat1 - (lat1 - lat0) / 6.0);
    let n = (libm::sin(p1 * rad) + libm::sin(p2 * rad)) / 2.0;
    let c = pow_int(libm::cos(p1 * rad), 2) + 2.0 * n * libm::sin(p1 * rad);
    let big = s / rad;
    let r0 = if plane == Plane::Albers {
        max2(0.0, c - 2.0 * n * libm::sin(middle * rad)).sqrt() / n
    } else {
        0.0
    };
    Projection {
        plane,
        sign,
        s,
        rad,
        deg: rad,
        big,
        n,
        c,
        r0,
        middle,
        lon0,
        sin1: libm::sin(middle * rad),
        cos1: libm::cos(middle * rad),
        a: [1.340264, -0.081106, 0.000893, 0.003796],
        mm: 3f64.sqrt() / 2.0,
    }
}

/// The projections the snapshots go through: each plane, Albers on both hemispheres
pub(crate) fn projections() -> Vec<(&'static str, Projection)> {
    vec![
        ("flat", projection(Plane::Flat, 1.0, -10.0, 60.0, 25.0, 0.0)),
        ("equal-earth", projection(Plane::Earth, 1.0, -90.0, 90.0, 0.0, 0.0)),
        ("albers", projection(Plane::Albers, 1.0, 30.0, 60.0, 45.0, 10.0)),
        (
            "albers-south",
            projection(Plane::Albers, 1.0, -50.0, -20.0, -35.0, 140.0),
        ),
        ("lambert", projection(Plane::Lambert, 1.0, 30.0, 60.0, 45.0, 10.0)),
        ("polar-north", projection(Plane::Polar, 1.0, 50.0, 90.0, 70.0, 0.0)),
        ("polar-south", projection(Plane::Polar, -1.0, -90.0, -50.0, -70.0, 0.0)),
    ]
}

/// A map on a projection: its page and frame all 0 (each test sets what it needs)
pub(crate) fn map(projection: Projection) -> Map {
    Map {
        curved: matches!(projection.plane, Plane::Earth | Plane::Albers | Plane::Lambert),
        projection,
        pole: false,
        k: 1.0,
        x0: 0.0,
        y0: 0.0,
        unit: 1.0,
        step: 1.0,
        left: 0.0,
        right: 0.0,
        bottom: 0.0,
        top: 0.0,
        cx: 0.0,
        cy: 0.0,
        w: 0.0,
        h: 0.0,
        fx0: 0.0,
        fx1: 0.0,
        fy0: 0.0,
        fy1: 0.0,
        spans: vec![0.0],
        full: 360.0 * S,
        edge: 180.0 * S,
        world_edge: false,
        before_cell: 0.0,
        antipode: None,
    }
}

/// A flat map (equirectangular), its scale S
pub(crate) fn flat_map() -> Map {
    map(projection(Plane::Flat, 1.0, -10.0, 60.0, 25.0, 0.0))
}

/// Points in degrees, in atlas units
pub(crate) fn deg(points: &[P]) -> Vec<P> {
    points.iter().map(|&(x, y)| (x * S, y * S)).collect()
}

/// Numbers' exact bits against a snapshot's: on a difference, the snapshot as it would be now,
/// to compare (the arithmetic changed: the maps' SVG compared before it is taken)
pub(crate) fn check_bits(name: &str, got: &[f64], expected: &[u64]) {
    let bits: Vec<u64> = got.iter().map(|v| v.to_bits()).collect();
    if bits != expected {
        let mut now = String::new();
        for chunk in bits.chunks(4) {
            let row: Vec<String> = chunk.iter().map(|b| format!("0x{b:016x}")).collect();
            now.push_str(&format!("    {},\n", row.join(", ")));
        }
        panic!("{name}: the numbers changed; now:\n{now}");
    }
}

/// Points' coordinates one after the other
pub(crate) fn coords(points: &[P]) -> Vec<f64> {
    points.iter().flat_map(|&(x, y)| [x, y]).collect()
}

/// CBOR as Typst's cbor.encode writes it (definite lengths; a float in f64 here: the reader
/// takes any width)
pub(crate) enum C {
    F(f64),
    I(i64),
    B(bool),
    Null,
    T(&'static str),
    A(Vec<C>),
    M(Vec<(&'static str, C)>),
}

fn head(out: &mut Vec<u8>, major: u8, n: u64) {
    let m = major << 5;
    match n {
        0..=23 => out.push(m | n as u8),
        24..=0xff => out.extend([m | 24, n as u8]),
        0x100..=0xffff => {
            out.push(m | 25);
            out.extend((n as u16).to_be_bytes());
        }
        0x1_0000..=0xffff_ffff => {
            out.push(m | 26);
            out.extend((n as u32).to_be_bytes());
        }
        _ => {
            out.push(m | 27);
            out.extend(n.to_be_bytes());
        }
    }
}

impl C {
    pub(crate) fn bytes(&self) -> Vec<u8> {
        let mut out = Vec::new();
        self.write(&mut out);
        out
    }

    fn write(&self, out: &mut Vec<u8>) {
        match self {
            C::F(v) => {
                out.push(0xfb);
                out.extend(v.to_bits().to_be_bytes());
            }
            C::I(v) if *v >= 0 => head(out, 0, *v as u64),
            C::I(v) => head(out, 1, (-1 - *v) as u64),
            C::B(v) => out.push(if *v { 0xf5 } else { 0xf4 }),
            C::Null => out.push(0xf6),
            C::T(t) => {
                head(out, 3, t.len() as u64);
                out.extend(t.as_bytes());
            }
            C::A(a) => {
                head(out, 4, a.len() as u64);
                for v in a {
                    v.write(out);
                }
            }
            C::M(m) => {
                head(out, 5, m.len() as u64);
                for (k, v) in m {
                    C::T(k).write(out);
                    v.write(out);
                }
            }
        }
    }
}

/// Points as CBOR: ((x, y), ...)
pub(crate) fn cbor_points(points: &[P]) -> C {
    C::A(points.iter().map(|&(x, y)| C::A(vec![C::F(x), C::F(y)])).collect())
}

/// The snapshots' grid, in degrees: the origin, the 180th meridian both ways, the poles, the
/// corners, points beyond a turn, the conics' middle (10, 45) and its antipode (-170, -45)
pub(crate) const GRID: [P; 24] = [
    (0.0, 0.0),
    (180.0, 0.0),
    (-180.0, 0.0),
    (0.0, 90.0),
    (0.0, -90.0),
    (180.0, 90.0),
    (-180.0, -90.0),
    (179.999, 89.999),
    (-179.999, -89.999),
    (45.5, 30.25),
    (-120.0, -45.0),
    (90.0, 60.0),
    (-90.0, 66.5),
    (200.0, 10.0),
    (-540.0, -10.0),
    (370.0, 45.0),
    (10.0, 45.0),
    (-170.0, -45.0),
    (140.0, -35.0),
    (-40.0, -35.0),
    (2.3522, 48.8566),
    (-73.9857, 40.7484),
    (151.2093, -33.8688),
    (0.1, -0.1),
];
