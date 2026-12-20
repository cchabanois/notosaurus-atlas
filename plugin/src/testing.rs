//! The tests' own: projections and maps as frame.typ's plane-of and map-projection make them, CBOR
//! as Typst's cbor.encode writes it, and the snapshots' check (exact bits)

use crate::answer::head;
use crate::calc::{max2, pow_int};
use crate::map::{Clip, Map, PLANES, Page, Plane, Projection};
use crate::{P, PT};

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
        clip: Clip {
            step: 1.0,
            fx0: 0.0,
            fx1: 0.0,
            fy0: 0.0,
            fy1: 0.0,
            full: 360.0 * S,
            edge: 180.0 * S,
            world_edge: false,
            before_cell: 0.0,
            antipode: None,
            curved: matches!(projection.plane, Plane::Earth | Plane::Albers | Plane::Lambert),
            pole: false,
        },
        projection,
        page: Page {
            x_scale: 1.0,
            x0: 0.0,
            y0: 0.0,
            unit: 1.0,
            left: 0.0,
            right: 0.0,
            bottom: 0.0,
            top: 0.0,
            cx: 0.0,
            cy: 0.0,
            w: 0.0,
            h: 0.0,
            spans: vec![0.0],
        },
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

/// CBOR as Typst's cbor.encode writes it (definite lengths, heads in their shortest width; a
/// float in f64 here: the reader takes any width), and what Typst never writes, for the plugin to
/// refuse
pub(crate) enum C {
    F(f64),
    I(i64),
    /// (a positive integer of CBOR's, beyond Typst's 64 bits signed too)
    Pos(u64),
    /// (a negative integer of CBOR's, -1 - n, beyond Typst's 64 bits signed too)
    Neg(u64),
    B(bool),
    Null,
    T(&'static str),
    A(Vec<C>),
    M(Vec<(&'static str, C)>),
    /// (bytes as they are: a head of a length no input holds, a value cut short)
    Raw(Vec<u8>),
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
            C::Pos(n) => head(out, 0, *n),
            C::Neg(n) => head(out, 1, *n),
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
            C::Raw(b) => out.extend(b),
        }
    }
}

/// A projection's name, as Typst names it (frame.typ's pick-projection)
pub(crate) fn name(plane: Plane) -> &'static str {
    PLANES.iter().find(|(_, p)| *p == plane).unwrap().0
}

/// A config's levels as plugin.typ's builders make them (`projection-config`, `page-config`,
/// `clip-config`): `projection`'s name and constants; a page of the whole world, a point a
/// degree, seen at no turn; its clip the world (equirectangular's)
pub(crate) fn levels(projection: &Projection) -> [(&'static str, Vec<(&'static str, C)>); 3] {
    let p = projection;
    let s = p.s;
    let projection = vec![
        ("name", C::T(name(p.plane))),
        ("sign", C::F(p.sign)),
        ("s", C::F(s)),
        ("rad", C::F(p.rad)),
        ("deg", C::F(p.deg)),
        ("big", C::F(p.big)),
        ("n", C::F(p.n)),
        ("c", C::F(p.c)),
        ("r0", C::F(p.r0)),
        ("middle", C::F(p.middle)),
        ("lon0", C::F(p.lon0)),
        ("sin1", C::F(p.sin1)),
        ("cos1", C::F(p.cos1)),
        ("a1", C::F(p.a[0])),
        ("a2", C::F(p.a[1])),
        ("a3", C::F(p.a[2])),
        ("a4", C::F(p.a[3])),
        ("mm", C::F(p.mm)),
    ];
    let page = vec![
        ("x-scale", C::F(1.0)),
        ("x0", C::F(-180.0 * s)),
        ("y0", C::F(90.0 * s)),
        ("unit", C::F(PT / s)),
        ("left", C::F(-180.0 * s)),
        ("right", C::F(180.0 * s)),
        ("bottom", C::F(-90.0 * s)),
        ("top", C::F(90.0 * s)),
        ("cx", C::F(0.0)),
        ("cy", C::F(0.0)),
        ("w", C::F(360.0 * s)),
        ("h", C::F(180.0 * s)),
        ("spans", C::A(vec![C::F(0.0)])),
    ];
    let clip = vec![
        ("step", C::F(1.0)),
        ("fx0", C::F(-180.0 * s)),
        ("fx1", C::F(180.0 * s)),
        ("fy0", C::F(-90.0 * s)),
        ("fy1", C::F(90.0 * s)),
        ("full", C::F(360.0 * s)),
        ("edge", C::F(180.0 * s)),
        ("world-edge", C::B(false)),
        ("before-cell", C::F(0.5 * s)),
        ("antipode", C::Null),
        (
            "curved",
            C::B(matches!(p.plane, Plane::Earth | Plane::Albers | Plane::Lambert)),
        ),
        ("pole", C::B(p.plane == Plane::Polar)),
    ];
    [("projection", projection), ("page", page), ("clip", clip)]
}

/// A config of a map's first `depth` levels (1: the projection, `project`'s; 2: its page too,
/// `paged`'s and `inside`'s; 3: its clip too, the rest's), as `levels` makes them; `more` the
/// settings changed or added (`level.key`: `page.spans`), or removed (`C::Raw` of no bytes)
pub(crate) fn config_of(projection: &Projection, depth: usize, more: Vec<(&'static str, C)>) -> Vec<u8> {
    let mut levels: Vec<(&'static str, Vec<(&'static str, C)>)> = levels(projection).into_iter().take(depth).collect();
    for (path, v) in more {
        let (level, key) = path.split_once('.').unwrap_or_else(|| panic!("{path}: level.key"));
        let settings = &mut levels.iter_mut().find(|(l, _)| *l == level).unwrap().1;
        settings.retain(|(k, _)| *k != key);
        if !matches!(&v, C::Raw(b) if b.is_empty()) {
            settings.push((key, v));
        }
    }
    C::M(levels.into_iter().map(|(l, settings)| (l, C::M(settings))).collect()).bytes()
}

/// A config of all three levels (`config_of`'s)
pub(crate) fn config(projection: &Projection, more: Vec<(&'static str, C)>) -> Vec<u8> {
    config_of(projection, 3, more)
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
