//! Points on land: a point within rings (geometry.typ's on-land, once), a name's spots on its
//! country's land (place-names' search: its corners and its sides' middles back on the atlas, a
//! curved plane's through its inverse, plane-of's unflat)

use crate::P;
use crate::calc::{max2, min2, pow_int};
use crate::cbor::Reader;
use crate::map::{Map, Plane};

/// Rings of the atlas, each with its lowest and highest y: a point above or below one crosses
/// none of its sides (their test compares y alone, exactly)
pub(crate) struct Rings(Vec<(Vec<P>, f64, f64)>);

impl Rings {
    pub(crate) fn new(rings: Vec<Vec<P>>) -> Self {
        Self(
            rings
                .into_iter()
                .map(|ring| {
                    let (mut lo, mut hi) = (f64::INFINITY, f64::NEG_INFINITY);
                    for &(_, y) in &ring {
                        lo = min2(lo, y);
                        hi = max2(hi, y);
                    }
                    (ring, lo, hi)
                })
                .collect(),
        )
    }

    /// A point within one of the rings
    pub(crate) fn any(&self, q: P) -> bool {
        self.0
            .iter()
            .any(|(ring, lo, hi)| q.1 >= *lo && q.1 < *hi && within(ring, q))
    }
}

/// A point within a ring (even-odd: a ray to its east crossing its sides an odd number of
/// times), as on-land worked it out: each side from the point before (the last's before the
/// first)
pub(crate) fn within(ring: &[P], (x, y): P) -> bool {
    let mut inside = false;
    let Some(&last) = ring.last() else {
        return false;
    };
    let mut a = last;
    for &b in ring {
        if (a.1 > y) != (b.1 > y) && x < a.0 + (y - a.1) * (b.0 - a.0) / (b.1 - a.1) {
            inside = !inside;
        }
        a = b;
    }
    inside
}

/// A name's spots `spots_on_land` is given: its width (w), its height (h), each spot's top left
/// (at); raw lengths
pub(crate) struct Spots {
    pub(crate) w: f64,
    pub(crate) h: f64,
    pub(crate) at: Vec<P>,
}

impl Spots {
    pub(crate) fn read(bytes: &[u8]) -> Result<Self, String> {
        let mut spots = Self {
            w: 0.0,
            h: 0.0,
            at: Vec::new(),
        };
        Reader::new(bytes).dict("spots have no", |key, r| {
            match key {
                "w" => spots.w = r.num()?,
                "h" => spots.h = r.num()?,
                "at" => spots.at = r.points()?,
                _ => return Ok(false),
            }
            Ok(true)
        })?;
        Ok(spots)
    }
}

impl Map {
    /// plane-of's unflat: a point of a curved plane back to the atlas's
    fn unflat(&self, (u, v): P) -> P {
        let (s, rad, big) = (self.s, self.rad, self.big);
        match self.plane {
            Plane::Earth => {
                // (its parametric latitude found again by Newton's method, a few steps)
                let ([a1, a2, a3, a4], mm) = (self.a, self.mm);
                let target = v / big;
                let mut t = target;
                for _ in 0..8 {
                    let (t2, t6) = (t * t, pow_int(t, 6));
                    t -= (t * (a1 + a2 * t2 + t6 * (a3 + a4 * t2)) - target)
                        / (a1 + 3.0 * a2 * t2 + t6 * (7.0 * a3 + 9.0 * a4 * t2));
                }
                let (t2, t6) = (t * t, pow_int(t, 6));
                let lon = mm * u / big * (a1 + 3.0 * a2 * t2 + t6 * (7.0 * a3 + 9.0 * a4 * t2)) / libm::cos(t);
                (
                    lon / rad * s,
                    libm::asin(max2(-1.0, min2(1.0, libm::sin(t) / mm))) / rad * s,
                )
            }
            Plane::Albers => {
                let (n, c, r0, middle, lon0) = (self.n, self.c, self.r0, self.middle, self.lon0);
                let (a, b) = (u / big, r0 - (v - middle * s) / big);
                let r = (a * a + b * b).sqrt() * (if n < 0.0 { -1.0 } else { 1.0 });
                // (calc.atan2(x, y): the angle of (x, y))
                let t = if n < 0.0 {
                    libm::atan2(-a, -b)
                } else {
                    libm::atan2(a, b)
                };
                let q = (c - pow_int(r * n, 2)) / (2.0 * n);
                ((lon0 + t / n / rad) * s, libm::asin(max2(-1.0, min2(1.0, q))) / rad * s)
            }
            Plane::Lambert => {
                let (sin1, cos1, middle, lon0) = (self.sin1, self.cos1, self.middle, self.lon0);
                let (a, b) = (u / big, (v - middle * s) / big);
                let rho = (a * a + b * b).sqrt();
                if rho < 1e-9 {
                    return (lon0 * s, middle * s);
                }
                let cc = 2.0 * libm::asin(min2(1.0, rho / 2.0));
                let (sc, ccos) = (libm::sin(cc), libm::cos(cc));
                let lat = libm::asin(max2(-1.0, min2(1.0, ccos * sin1 + b * sc * cos1 / rho)));
                let lon = libm::atan2(a * sc, rho * cos1 * ccos - b * sin1 * sc);
                ((lon0 + lon / rad) * s, lat / rad * s)
            }
            // (a polar map's names: on no land)
            Plane::Polar | Plane::Flat => (u, v),
        }
    }

    /// A point of the page (raw) back on the atlas (place-names' back): on a curved plane
    /// through its inverse
    fn back(&self, (qx, qy): P) -> P {
        let (u, v) = (
            qx / self.unit + self.cx - self.w / 2.0,
            self.cy + self.h / 2.0 - qy / self.unit,
        );
        if self.curved {
            self.unflat((u, v))
        } else {
            (u / self.k, v)
        }
    }

    /// A name's spots (each its top left on the page, raw; `w`, `h` its size) on its land: its
    /// corners and its sides' middles back on the atlas, each within one of the rings (on a frame
    /// across the 180th meridian, a turn east or west too; on a curved plane, always)
    pub(crate) fn on_land(&self, rings: &Rings, w: f64, h: f64, spots: &[P]) -> Vec<bool> {
        let full = self.full;
        let curved_turns = [0.0, full, -full];
        let turns: &[f64] = if self.curved { &curved_turns } else { &self.spans };
        spots
            .iter()
            .map(|&(ax, ay)| {
                [
                    (ax, ay),
                    (ax + w / 2.0, ay),
                    (ax + w, ay),
                    (ax, ay + h),
                    (ax + w / 2.0, ay + h),
                    (ax + w, ay + h),
                ]
                .into_iter()
                .all(|q| {
                    let (qx, qy) = self.back(q);
                    turns.iter().any(|&d| rings.any((qx - d, qy)))
                })
            })
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testing::{GRID, S, check_bits, coords, deg, flat_map, map, projections};

    /// Each curved plane's points back (plane-of's unflat), to the last bit: the grid's flats
    /// back, then points of the plane of their own (its origin, beyond its reach: asin's clamps;
    /// Lambert's middle and a point a hair from it: rho < 1e-9)
    #[test]
    fn unflat_snapshot() {
        for (name, projection) in projections() {
            let expected: &[u64] = match name {
                "equal-earth" => &UNFLAT_EQUAL_EARTH,
                "albers" => &UNFLAT_ALBERS,
                "albers-south" => &UNFLAT_ALBERS_SOUTH,
                "lambert" => &UNFLAT_LAMBERT,
                // (a polar or flat plane's: its points as they are)
                _ => {
                    let m = map(projection);
                    for &q in &GRID {
                        assert_eq!(m.unflat(q), q);
                    }
                    continue;
                }
            };
            let m = map(projection);
            let (big, middle) = (m.big, m.middle * S);
            let mut plane = m.flats(&deg(&GRID));
            plane.extend([
                (0.0, 0.0),
                (0.0, middle),
                (1e-6, middle),
                (1e-3, middle),
                (0.5 * big, -0.3 * big),
                (3.0 * big, 3.0 * big),
                (-3.0 * big, -3.0 * big),
            ]);
            let back: Vec<P> = plane.iter().map(|&q| m.unflat(q)).collect();
            check_bits(&format!("unflat {name}"), &coords(&back), expected);
        }
    }

    #[test]
    fn lambert_middle_back_as_it_is() {
        let (_, projection) = projections().into_iter().find(|(n, _)| *n == "lambert").unwrap();
        let m = map(projection);
        let middle = (m.lon0 * S, m.middle * S);
        assert_eq!(m.unflat((0.0, m.middle * S)), middle);
        assert_eq!(m.unflat((1e-6, m.middle * S)), middle);
        assert_ne!(m.unflat((1e-3, m.middle * S)), middle);
    }

    #[test]
    fn within_a_ring() {
        let square = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)];
        assert!(within(&square, (5.0, 5.0)));
        assert!(!within(&square, (15.0, 5.0)));
        assert!(!within(&square, (-1.0, 5.0)));
        // (its sides: the west and the south within, the east and the north not: the ray to the
        // east, a side's lower end counted, its upper not)
        assert!(within(&square, (0.0, 5.0)));
        assert!(!within(&square, (10.0, 5.0)));
        assert!(within(&square, (5.0, 0.0)));
        assert!(!within(&square, (5.0, 10.0)));
        // (its vertices: the south-west within, the others not)
        assert!(within(&square, (0.0, 0.0)));
        assert!(!within(&square, (10.0, 0.0)));
        assert!(!within(&square, (10.0, 10.0)));
        assert!(!within(&square, (0.0, 10.0)));
        // (a horizontal side within: crossed by no ray)
        let notched = [
            (0.0, 0.0),
            (10.0, 0.0),
            (10.0, 10.0),
            (5.0, 10.0),
            (5.0, 5.0),
            (0.0, 5.0),
        ];
        assert!(within(&notched, (2.0, 2.0)));
        assert!(!within(&notched, (2.0, 7.0)));
        assert!(!within(&notched, (2.0, 5.0)));
        assert!(within(&notched, (7.0, 5.0)));
        // (none, a point, a line: nothing within)
        assert!(!within(&[], (0.0, 0.0)));
        assert!(!within(&[(0.0, 0.0)], (0.0, 0.0)));
        assert!(!within(&[(0.0, 0.0), (10.0, 10.0)], (2.0, 5.0)));
    }

    #[test]
    fn rings_any_even_odd_each() {
        let rings = Rings::new(vec![
            vec![(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)],
            // (a ring within the first: within it too, each ring tested alone)
            vec![(2.0, 2.0), (4.0, 2.0), (4.0, 4.0), (2.0, 4.0)],
            vec![(20.0, 0.0), (30.0, 0.0), (25.0, 10.0)],
            vec![],
        ]);
        assert!(rings.any((5.0, 5.0)));
        assert!(rings.any((3.0, 3.0)));
        assert!(rings.any((25.0, 5.0)));
        assert!(!rings.any((15.0, 5.0)));
        // (a ring's lowest y within it, its highest not: as within's)
        assert!(rings.any((5.0, 0.0)));
        assert!(!rings.any((5.0, 10.0)));
        assert!(!Rings::new(vec![]).any((0.0, 0.0)));
        assert!(!Rings::new(vec![vec![]]).any((0.0, 0.0)));
    }

    #[test]
    fn spots_on_a_flat_land() {
        let mut m = flat_map();
        // (the page: a raw unit an atlas unit, the frame's middle at the origin, y upwards)
        (m.unit, m.cx, m.cy, m.w, m.h) = (1.0, 0.0, 0.0, 100.0, 100.0);
        let rings = Rings::new(vec![vec![(0.0, 0.0), (40.0, 0.0), (40.0, 40.0), (0.0, 40.0)]]);
        // (a spot's top left (ax, ay) on the page: (ax - 50, 50 - ay) on the atlas)
        let spots = [(60.0, 20.0), (60.0, 5.0), (80.0, 20.0), (40.0, 20.0)];
        assert_eq!(m.on_land(&rings, 10.0, 10.0, &spots), vec![true, false, false, false]);
        // (across the 180th meridian: a turn east or west too)
        m.spans = vec![0.0, 3600.0];
        let far = Rings::new(vec![vec![(3600.0, 0.0), (3640.0, 0.0), (3640.0, 40.0), (3600.0, 40.0)]]);
        assert_eq!(m.on_land(&far, 10.0, 10.0, &[(60.0, 20.0)]), vec![false]);
        m.spans = vec![0.0, -3600.0];
        assert_eq!(m.on_land(&far, 10.0, 10.0, &[(60.0, 20.0)]), vec![true]);
    }

    #[rustfmt::skip]
    const UNFLAT_EQUAL_EARTH: [u64; 62] = [
        0x0000000000000000, 0x0000000000000000, 0x40d1940000000001, 0x0000000000000000,
        0xc0d1940000000001, 0x0000000000000000, 0x0000000000000000, 0x40c1940000000000,
        0x0000000000000000, 0xc0c1940000000000, 0x40d1940000000000, 0x40c1940000000000,
        0xc0d1940000000000, 0xc0c1940000000000, 0x40d193f999999999, 0x40c193f333332b3c,
        0xc0d193f999999999, 0xc0c193f333332b3c, 0x40b1c60000000000, 0x40a7a20000000000,
        0xc0c76fffffffffff, 0xc0b193ffffffffff, 0x40c1940000000000, 0x40b76fffffffffff,
        0xc0c1940000000001, 0x40b9fa0000000000, 0x40d3880000000002, 0x408f400000000000,
        0xc0ea5e0000000002, 0xc08f400000000000, 0x40e2110000000000, 0x40b193ffffffffff,
        0x408f400000000000, 0x40b193ffffffffff, 0xc0d09a0000000001, 0xc0b193ffffffffff,
        0x40cb580000000002, 0xc0ab580000000000, 0xc0af400000000002, 0xc0ab580000000000,
        0x406d670a3d70a3d8, 0x40b315a8f5c28f5d, 0xc0bce691eb851eb6, 0x40afd5ae147ae144,
        0x40cd88770a3d70a8, 0xc0aa75c28f5c28f4, 0x4024000000000000, 0xc024000000000000,
        0x0000000000000000, 0x0000000000000000, 0x0000000000000000, 0x0000000000000000,
        0x3eb3792e1581b2fd, 0x0000000000000000, 0x3f5304570100a8cb, 0x0000000000000000,
        0x40aa6720fc2aa715, 0xc09746cd59364e7a, 0xc111f4c8d86d2fcc, 0x40c1940000000000,
        0x4111f4c8d86d2fcc, 0xc0c1940000000000,
    ];
    #[rustfmt::skip]
    const UNFLAT_ALBERS: [u64; 62] = [
        0x0000000000000000, 0xbd8011ec542d3991, 0x40d1940000000002, 0xbd9011ec542d3991,
        0x40d1940000000002, 0xbd9011ec542d3991, 0xbd49000000000000, 0x40c1940000000000,
        0x0000000000000000, 0xc0c1940000000000, 0x40d1940000000000, 0x40c1940000000000,
        0x40d1940000000000, 0xc0c1940000000000, 0x40d193f999999999, 0x40c193f333332b3c,
        0x40d1940666666667, 0xc0c193f33334644f, 0x40b1c5ffffffffff, 0x40a7a1fffffffffe,
        0xc0c7700000000002, 0xc0b193fffffffff7, 0x40c1940000000000, 0x40b7700000000002,
        0xc0c1940000000000, 0x40b9fa0000000000, 0xc0cf400000000003, 0x408f400000000003,
        0x40d1940000000000, 0xc08f400000000003, 0x408f400000000000, 0x40b193fffffffffe,
        0x408f400000000000, 0x40b193fffffffffe, 0x40d28e0000000001, 0xc0b1940000000001,
        0x40cb580000000000, 0xc0ab580000000000, 0xc0af400000000003, 0xc0ab57fffffffffa,
        0x406d670a3d70a3d3, 0x40b315a8f5c28f5e, 0xc0bce691eb851eb6, 0x40afd5ae147ae147,
        0x40cd88770a3d70a5, 0xc0aa75c28f5c28fc, 0x4024000000000050, 0xc023ffffffffff17,
        0x408f400000000000, 0xc07395263ebbd4e7, 0x408f400000000000, 0x40b193fffffffffe,
        0x408f400000c0b7c0, 0x40b193fffffffffe, 0x408f4002f0cdc3ed, 0x40b193ffffffffa1,
        0x40a6f02532a049d2, 0xc0a9db4c9d4a09ab, 0x40d0b04d0b5983e5, 0xc0c1940000000000,
        0xc0ac2e80942c2ee8, 0xc0c1940000000000,
    ];
    #[rustfmt::skip]
    const UNFLAT_ALBERS_SOUTH: [u64; 62] = [
        0xbd89000000000000, 0xbd73cfa832d99b40, 0x40d1940000000000, 0xbd73cfa832d99b40,
        0x40d1940000000000, 0xbd73cfa832d99b40, 0xbd89000000000000, 0x40c1940000000000,
        0xbd89000000000000, 0xc0c1940000000000, 0x40d1940000000000, 0x40c193fff79b6884,
        0x40d1940000000000, 0xc0c1940000000000, 0x40d193f999999999, 0x40c193f333332b3c,
        0x40d1940666666667, 0xc0c193f333332b3c, 0x40b1c5fffffffffe, 0x40a7a1fffffffffe,
        0x40d7700000000000, 0xc0b193fffffffffe, 0x40c1940000000000, 0x40b7700000000008,
        0x40da5e0000000000, 0x40b9fa000000000b, 0x40d3880000000000, 0x408f3fffffffffc3,
        0x40d1940000000000, 0xc08f400000000013, 0x408f400000000000, 0x40b1940000000003,
        0x408f400000000000, 0x40b1940000000003, 0x40d28e0000000000, 0xc0b193fffffffffe,
        0x40cb580000000000, 0xc0ab580000000000, 0x40df400000000000, 0xc0ab580000000000,
        0x406d670a3d70a460, 0x40b315a8f5c28f64, 0x40dbee5b851eb852, 0x40afd5ae147ae14a,
        0x40cd88770a3d70a5, 0xc0aa75c28f5c28f4, 0x4023fffffffffec0, 0xc024000000000527,
        0x40cb580000000000, 0x4061a4c9b3dafdc4, 0x40cb580000000000, 0xc0ab580000000000,
        0x40cb5800000a65e1, 0xc0ab580000000000, 0x40cb5800289df87b, 0xc0ab57ffffffff7a,
        0x40d071eaf8c76b6e, 0xc0944e6878e6569a, 0x40d2fdb6a0270bf7, 0x40c1940000000000,
        0xc0b3d543ec7108b7, 0x40c1940000000000,
    ];
    #[rustfmt::skip]
    const UNFLAT_LAMBERT: [u64; 62] = [
        0x3d49000000000000, 0x3d70c92ef77673a7, 0x40d1940000000000, 0x3d922f4836c052a0,
        0x40d1940000000000, 0x3d922f4836c052a0, 0x4088b0d0657f3e87, 0x40c1940000000000,
        0x408b4a3bbb74f2e4, 0xc0c1940000000000, 0x4092e797cd4060bc, 0x40c1940000000000,
        0x40d26e51dddba797, 0xc0c1940000000000, 0x40d193f99999a336, 0x40c193f33332dcf7,
        0x40d194066666747d, 0xc0c193f333332b3c, 0x40b1c60000000001, 0x40a7a20000000000,
        0xc0c7700000000000, 0xc0b1940000000001, 0x40c1940000000000, 0x40b76fffffffffff,
        0xc0c1940000000001, 0x40b9fa0000000000, 0xc0cf400000000000, 0x408f40000000001b,
        0x40d1940000000000, 0xc08f3ffffffffff4, 0x408f400000000000, 0x40b1940000000000,
        0x408f400000000000, 0x40b1940000000000, 0x408f400000000000, 0x40b1940000000000,
        0x40cb57fffffffffb, 0xc0ab57fffffffff8, 0xc0af3ffffffffffe, 0xc0ab57fffffffffd,
        0x406d670a3d70a3da, 0x40b315a8f5c28f5d, 0xc0bce691eb851eb6, 0x40afd5ae147ae147,
        0x40cd88770a3d709e, 0xc0aa75c28f5c28e9, 0x4024000000000050, 0xc023ffffffffff38,
        0x408f400000000000, 0xc05f209fb41ad175, 0x408f400000000000, 0x40b1940000000000,
        0x408f400000000000, 0x40b1940000000000, 0x408f4002e5748800, 0x40b193ffffffff9f,
        0x40ac384d7cb6daa5, 0xc0a311730602e77d, 0x40d28e0000000000, 0xc0b193ffffffffff,
        0xc0d09a0000000000, 0xc0b1940000000001,
    ];
}
