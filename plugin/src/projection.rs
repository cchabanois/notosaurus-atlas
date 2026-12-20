//! The projection: points on the projection's plane (map-projection's `flats`) and a curved
//! plane's back on the atlas's (plane-of's `unflat`), a long side cut every degree, a curved
//! plane's ring thinned on the atlas's grid

use std::borrow::Cow;

use crate::P;
use crate::calc::{bounds, max2, min2, pow_int, round0};
use crate::map::{Map, Plane, Projection};

/// The longest side `densified` cuts, in degrees: ten turns of the world (a side of the atlas's
/// spans one at most, or a turn more seen east or west)
const LONGEST_SIDE: f64 = 3600.0;

/// Equal Earth's polynomial in its parametric latitude t (`t2` its square, `t6` its sixth
/// power): its y over t, in radians `big` long, and that y's derivative in t, as plane-of's
/// `unflat` writes them
#[inline]
fn equal_earth([a1, a2, a3, a4]: [f64; 4], t2: f64, t6: f64) -> (f64, f64) {
    (
        a1 + a2 * t2 + t6 * (a3 + a4 * t2),
        a1 + 3.0 * a2 * t2 + t6 * (7.0 * a3 + 9.0 * a4 * t2),
    )
}

/// A longitude's difference `d` from the middle meridian, in degrees, taken the short way round
/// (within half a turn: Chukotka's beside Alaska's)
#[inline]
fn short_way(d: f64) -> f64 {
    d - 360.0 * round0(d / 360.0)
}

/// Points thinned on the atlas's grid, a cell `cell` wide: one a cell for each run in it, the
/// first
pub(crate) fn grid_thinned(points: &[P], cell: f64) -> Vec<P> {
    let mut kept = Vec::new();
    let mut last: Option<(f64, f64)> = None;
    for &(x, y) in points {
        let here = ((x / cell).floor(), (y / cell).floor());
        if last != Some(here) {
            kept.push((x, y));
            last = Some(here);
        }
    }
    kept
}

impl Projection {
    /// Points on the projection's plane (map-projection's `flats`; plane-of's flats, once)
    pub(crate) fn flats(&self, points: &[P]) -> Vec<P> {
        let (s, rad, big) = (self.s, self.rad, self.big);
        let mut out = Vec::with_capacity(points.len());
        match self.plane {
            Plane::Earth => {
                let mm = self.mm;
                for &(x, y) in points {
                    let t = libm::asin(mm * libm::sin(y / s * rad));
                    let (t2, t6) = (t * t, pow_int(t, 6));
                    let (poly, slope) = equal_earth(self.a, t2, t6);
                    out.push((big * x / s * rad * libm::cos(t) / (mm * slope), big * t * poly));
                }
            }
            Plane::Albers => {
                let (n, c, r0, middle, lon0) = (self.n, self.c, self.r0, self.middle, self.lon0);
                for &(x, y) in points {
                    let t = n * short_way(x / s - lon0) * rad;
                    let r = max2(0.0, c - 2.0 * n * libm::sin(y / s * rad)).sqrt() / n;
                    out.push((big * r * libm::sin(t), middle * s + big * (r0 - r * libm::cos(t))));
                }
            }
            Plane::Lambert => {
                let (sin1, cos1, middle, lon0) = (self.sin1, self.cos1, self.middle, self.lon0);
                for &(x, y) in points {
                    let l = short_way(x / s - lon0) * rad;
                    let (sp, cp, cl) = (libm::sin(y / s * rad), libm::cos(y / s * rad), libm::cos(l));
                    let kk = (2.0 / max2(1e-9, 1.0 + sin1 * sp + cos1 * cp * cl)).sqrt();
                    out.push((
                        big * kk * cp * libm::sin(l),
                        middle * s + big * kk * (cos1 * sp - sin1 * cp * cl),
                    ));
                }
            }
            Plane::Polar => self.polar(points, &mut out),
            // (an equirectangular map has no plane: the drawing puts its points on the page as
            // they are, never through `flats`; `project` called on one all the same answers the
            // polar plane's numbers, as it always has)
            Plane::Flat => self.polar(points, &mut out),
        }
        out
    }

    /// The polar plane's points (`flats`'): the pole at the origin, a degree of latitude `s`
    /// long, after `out`'s
    fn polar(&self, points: &[P], out: &mut Vec<P>) {
        let (s, sign) = (self.s, self.sign);
        for &(x, y) in points {
            let (r, a) = (90.0 * s - sign * y, x / s * self.deg);
            out.push((r * libm::sin(a), -sign * r * libm::cos(a)));
        }
    }

    /// A point of a curved plane back to the atlas's (plane-of's `unflat`, its own copy)
    pub(crate) fn unflat(&self, (u, v): P) -> P {
        let (s, rad, big) = (self.s, self.rad, self.big);
        match self.plane {
            Plane::Earth => {
                // (its parametric latitude found again by Newton's method, a few steps)
                let mm = self.mm;
                let target = v / big;
                let mut t = target;
                for _ in 0..8 {
                    let (t2, t6) = (t * t, pow_int(t, 6));
                    let (poly, slope) = equal_earth(self.a, t2, t6);
                    t -= (t * poly - target) / slope;
                }
                let (t2, t6) = (t * t, pow_int(t, 6));
                let (_, slope) = equal_earth(self.a, t2, t6);
                let lon = mm * u / big * slope / libm::cos(t);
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

    /// A long side cut every degree (map-projection's densified, once; `closed`: the last point's
    /// to the first too, a ring's); a side of more than `LONGEST_SIDE` degrees (a point beyond the
    /// world, or not finite) refused, never cut into more points than memory holds
    pub(crate) fn densified(&self, points: &[P], closed: bool) -> Result<Vec<P>, String> {
        let s = self.s;
        let mut out = Vec::with_capacity(points.len());
        let n_pts = points.len();
        for i in 0..n_pts {
            let b = points[i];
            if i == 0 && !closed {
                out.push(b);
                continue;
            }
            let a = points[(i + n_pts - 1) % n_pts];
            let n = (max2((b.0 - a.0).abs(), (b.1 - a.1).abs()) / s).ceil();
            if n > LONGEST_SIDE {
                return Err(format!(
                    "a side of more than {LONGEST_SIDE} degrees, from {a:?} to {b:?}: a point beyond the world"
                ));
            }
            let mut j = 1.0;
            while j < n {
                out.push((a.0 + (b.0 - a.0) * j / n, a.1 + (b.1 - a.1) * j / n));
                j += 1.0;
            }
            out.push(b);
        }
        Ok(out)
    }
}

impl Map {
    /// A curved plane's ring thinned on the atlas's grid (map-clip's before, once); none round the
    /// antipode; on a plane not curved, the ring itself
    pub(crate) fn before<'p>(&self, points: &'p [P]) -> Cow<'p, [P]> {
        if !self.clip.curved {
            return Cow::Borrowed(points);
        }
        if let Some((ax, ay)) = self.clip.antipode
            && points.len() > 2
            && let Some([x0, y0, x1, y1]) = bounds(points)
        {
            let full = self.clip.full;
            if ay >= y0
                && ay <= y1
                && [-1.0, 0.0, 1.0]
                    .iter()
                    .any(|t| ax + t * full >= x0 && ax + t * full <= x1)
            {
                return Cow::Owned(Vec::new());
            }
        }
        Cow::Owned(grid_thinned(points, self.clip.before_cell))
    }
}

#[cfg(test)]
mod tests {
    use std::borrow::Cow;

    use crate::P;
    use crate::testing::{GRID, S, check_bits, coords, deg, flat_map, map, projections};

    /// Each projection's points (`flats`) on the grid, to the last bit: the reference,
    /// the Typst they replaced's own numbers
    #[test]
    fn flats_snapshot() {
        let points = deg(&GRID);
        for (name, projection) in projections() {
            let expected: &[u64] = match name {
                "flat" => &FLAT,
                "equal-earth" => &EQUAL_EARTH,
                "albers" => &ALBERS,
                "albers-south" => &ALBERS_SOUTH,
                "lambert" => &LAMBERT,
                "polar-north" => &POLAR_NORTH,
                "polar-south" => &POLAR_SOUTH,
                _ => unreachable!(),
            };
            check_bits(name, &coords(&projection.flats(&points)), expected);
        }
    }

    #[test]
    fn densified_cuts_every_degree() {
        let map = flat_map();
        let ring = deg(&[(0.0, 0.0), (2.5, 0.0), (2.5, 0.5)]);
        // (a ring: the side from the last to the first first, 2.5° in 3 steps; then 2.5° in 3
        // steps, 0.5° in one)
        let closed = map.projection.densified(&ring, true).unwrap();
        assert_eq!(closed.len(), 3 + 3 + 1);
        assert_eq!(
            closed[0],
            (250.0 + (0.0 - 250.0) * 1.0 / 3.0, 50.0 + (0.0 - 50.0) * 1.0 / 3.0)
        );
        assert_eq!(closed[2], ring[0]);
        assert_eq!(closed[3], (0.0 + (250.0 - 0.0) * 1.0 / 3.0, 0.0));
        assert_eq!(*closed.last().unwrap(), ring[2]);
        // (a line: no side from the last back to the first)
        let open = map.projection.densified(&ring, false).unwrap();
        assert_eq!(open.len(), 1 + 3 + 1);
        assert_eq!(open[0], ring[0]);
        assert_eq!(*open.last().unwrap(), ring[2]);
        assert!(map.projection.densified(&[], true).unwrap().is_empty());
    }

    #[test]
    fn before_drops_a_ring_round_the_antipode() {
        let mut map = crate::testing::map(crate::testing::projection(
            crate::map::Plane::Lambert,
            1.0,
            30.0,
            60.0,
            45.0,
            10.0,
        ));
        map.clip.before_cell = 0.5 * S;
        map.clip.antipode = Some((-170.0 * S, -45.0 * S));
        let around = deg(&[(-175.0, -50.0), (-165.0, -50.0), (-165.0, -40.0), (-175.0, -40.0)]);
        assert!(map.before(&around).is_empty());
        // (a turn east: the same)
        let east = deg(&[(185.0, -50.0), (195.0, -50.0), (195.0, -40.0), (185.0, -40.0)]);
        assert!(map.before(&east).is_empty());
        // (elsewhere: thinned on the grid, one point a cell for each run in it)
        let ring = deg(&[(0.0, 0.0), (0.1, 0.1), (0.2, 0.0), (1.0, 0.0), (1.1, 0.0), (0.0, 0.0)]);
        assert_eq!(map.before(&ring), deg(&[(0.0, 0.0), (1.0, 0.0), (0.0, 0.0)]));
        // (a flat map: as it is)
        map.clip.curved = false;
        assert!(matches!(map.before(&around), Cow::Borrowed(p) if p == around));
    }

    /// Each curved plane's points back (`unflat`), to the last bit: the grid's flats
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
                        assert_eq!(m.projection.unflat(q), q);
                    }
                    continue;
                }
            };
            let m = map(projection);
            let (big, middle) = (m.projection.big, m.projection.middle * S);
            let mut plane = m.projection.flats(&deg(&GRID));
            plane.extend([
                (0.0, 0.0),
                (0.0, middle),
                (1e-6, middle),
                (1e-3, middle),
                (0.5 * big, -0.3 * big),
                (3.0 * big, 3.0 * big),
                (-3.0 * big, -3.0 * big),
            ]);
            let back: Vec<P> = plane.iter().map(|&q| m.projection.unflat(q)).collect();
            check_bits(&format!("unflat {name}"), &coords(&back), expected);
        }
    }

    #[test]
    fn lambert_middle_back_as_it_is() {
        let (_, projection) = projections().into_iter().find(|(n, _)| *n == "lambert").unwrap();
        let m = map(projection);
        let middle = (m.projection.lon0 * S, m.projection.middle * S);
        assert_eq!(m.projection.unflat((0.0, m.projection.middle * S)), middle);
        assert_eq!(m.projection.unflat((1e-6, m.projection.middle * S)), middle);
        assert_ne!(m.projection.unflat((1e-3, m.projection.middle * S)), middle);
    }

    #[rustfmt::skip]
    const FLAT: [u64; 48] = [
        0x0000000000000000, 0xc0c1940000000000, 0x3d7363c9779e1e1b, 0x40c1940000000000,
        0xbd7363c9779e1e1b, 0x40c1940000000000, 0x0000000000000000, 0x8000000000000000,
        0x0000000000000000, 0xc0d1940000000000, 0x0000000000000000, 0x0000000000000000,
        0xbd8363c9779e1e1b, 0x40d1940000000000, 0x3ebd4821ce8e27ad, 0x3fb99999998940e4,
        0xbfd41b282493c81f, 0x40d193f9998e19e5, 0x40b0a5abe31426c3, 0xc0b05beecf8844e6,
        0xc0c6d5abe5d241ac, 0x40ba5dfffffffffd, 0x40a7700000000000, 0xbd49da61f4d2d2ce,
        0xc0a25c0000000000, 0xbd444066551c9c99, 0xc0a5605281cecfac, 0x40bd5d8a7cc4400d,
        0xbd90287d3903c3c1, 0x40c3880000000000, 0x40886b559afa149e, 0xc0b14fa2880e6c0f,
        0x40886b559afa14ae, 0xc0b14fa2880e6c0e, 0xc0a25080343b8f81, 0x40c9f773cc15a215,
        0x40bf62d859daef40, 0x40c2b3c71be6cae4, 0xc0bf62d859daef3c, 0xc0c2b3c71be6cae4,
        0x40651b8eb1db1a3a, 0xc0b00edf929a3a9b, 0xc0b27e0757e2213d, 0xc0953af566eb9b7c,
        0x40b74da9b94dd9fb, 0x40c533d64a9e73c3, 0x402f7368c0c2b469, 0xc0c198fe3e5309ae,
    ];
    #[rustfmt::skip]
    const EQUAL_EARTH: [u64; 48] = [
        0x0000000000000000, 0x0000000000000000, 0x40ce49ec7a1fcb86, 0x0000000000000000,
        0xc0ce49ec7a1fcb86, 0x0000000000000000, 0x0000000000000000, 0x40bd7beec01a185c,
        0x0000000000000000, 0xc0bd7beec01a185c, 0x40c1f1f16dc31f74, 0x40bd7beec01a185c,
        0xc0c1f1f16dc31f74, 0xc0bd7beec01a185c, 0x40c1f1eae54a4883, 0x40bd7beebffd6984,
        0xc0c1f1eae54a4883, 0xc0bd7beebffd6984, 0x40ac9d0360545b6d, 0x40aac03b37a82740,
        0xc0c14e515e2bdd7c, 0xc0b340c2d4deb192, 0x40b6d17a1378079b, 0x40b85b81250b592a,
        0xc0b55581f1543757, 0x40ba2cc0324c6e80, 0x40d0b4701f46e209, 0x40921678bca7b9c5,
        0xc0e68d30f706178c, 0xc0921678bca7b9c5, 0x40daae12c683a01f, 0x40b340c2d4deb192,
        0x40871317283a7ca5, 0x40b340c2d4deb192, 0xc0c884489abe2470, 0xc0b340c2d4deb192,
        0x40c57ee28cf18a67, 0xc0aead5c1227700a, 0xc0a89102ea389e2c, 0xc0aead5c1227700a,
        0x40651683d0b4365f, 0x40b4aa78172d05d0, 0xc0b5f6d455d3b26d, 0x40b1a1185720bf7d,
        0x40c75b1e988cebfd, 0xc0adc0b70bc4da0c, 0x40213b1e2b7810fc, 0xc02736cbcd72136e,
    ];
    #[rustfmt::skip]
    const ALBERS: [u64; 48] = [
        0xc092e58ef503fdd1, 0x40748a1c86c2fdc0, 0x40c12416bcb4e754, 0x40cd3df8b3e1868f,
        0x40c12416bcb4e754, 0x40cd3df8b3e1868f, 0xc0715048e38d644b, 0x40bf1a3bd1d287d2,
        0xc09a5f0247f7b186, 0xc0ac07b9f98bbf92, 0x409f68f0b1505c32, 0x40c61a2f5f5976ab,
        0x40c7ebc17f46f70e, 0x40d073de248c1366, 0x409f68fe36694014, 0x40c61a2c3ece124a,
        0x40c7ebb733e13f82, 0x40d073e7ab5d9fe2, 0x40a78fc0d73e3d3e, 0x40acbf27f9310288,
        0xc0c92d26037f3bc2, 0x40c43673e7ffc47e, 0x40ab45a159fe08ad, 0x40bea9cd892dcb76,
        0xc0aa72fb7d9d1175, 0x40c186d3faf9c3be, 0xc0bf55bef0a5b574, 0x40cc722a593cbeea,
        0x40c27f59c0b1be1e, 0x40cdf997f9a016b0, 0x0000000000000000, 0x40b1940000000000,
        0x0000000000000000, 0x40b1940000000000, 0x40c489632294a626, 0x40d145ec84975d0f,
        0x40c8343057ccafbe, 0x40c4342948b38bc5, 0xc0bba4082f747c9c, 0x404c0b07caedc480,
        0xc07ef8719c2e12ee, 0x40b3328310b7e048, 0xc0b48487ce6299e0, 0x40bb6191419e82f5,
        0x40c7d44f50efe1c3, 0x40c778ab457f3722, 0xc092b96057e3b50d, 0x4073efbf04149010,
    ];
    #[rustfmt::skip]
    const ALBERS_SOUTH: [u64; 48] = [
        0xc0c62b580a6ecbd5, 0xc0c28ab47f150402, 0x40b1596bfabe5978, 0xc08f938f629b7dcc,
        0x40b1596bfabe5978, 0xc08f938f629b7dcc, 0xc0ce507f277ef34e, 0xc0c0f871031b6e06,
        0xc0afff74fed5a8b6, 0xc0c54682e8f49c84, 0x40b7b9398a0b8255, 0x40a6bd8a893b1618,
        0x40990a7c8d8ce1ba, 0xc0be9811d96d15ee, 0x40b7b914b4dd451b, 0x40a6bda930e5987e,
        0x40990aa36e83fd3f, 0xc0be9815e4c3bb5f, 0xc0c5bb5637e5296d, 0xc0aaab2dec6e5e0a,
        0x40b75c048b515769, 0xc0be2b02eff10caa, 0xc0bc4b5636a72f26, 0x409c24e3ba028298,
        0x40cd03e09a5110f2, 0xc0bc5f89efe4e98b, 0x40bb03d6586fd752, 0xc095b0705e92587a,
        0x40aff892398d4a02, 0xc09ce5abd78e3778, 0xc0cb807dbdb6598b, 0xc0bd46091780c04f,
        0xc0cb807dbdb6598b, 0xc0bd46091780c04f, 0x40aa842a6d9585cb, 0xc0b4f4a638a94ea8,
        0x0000000000000000, 0xc0ab580000000000, 0x40bf4ddb04a4d2d7, 0xc0ca0d9250756e6b,
        0xc0cc628ea41beb88, 0xc0c0a82240cf1e08, 0x40cc06d6c5aaeef1, 0xc0c31e319ad04679,
        0x408c991ff35491d4, 0xc0aad78e7b3dd751, 0xc0c625f3feec77ed, 0xc0c285f230fcb44d,
    ];
    #[rustfmt::skip]
    const LAMBERT: [u64; 48] = [
        0xc090e13d35b384e3, 0x4064f7ac1cb0a240, 0x40a3f2f2923c4ec6, 0x40ccc9f8fc4f837f,
        0x40a3f2f2923c4ec6, 0x40ccc9f8fc4f837f, 0xbd328f94b72a4791, 0x40c15a9d5391a262,
        0xbd4667aa6177c74f, 0xc0b7c6e12d5a642e, 0x3d328f94b72a478f, 0x40c15a9d5391a262,
        0x3d4667aa6177c74d, 0xc0b7c6e12d5a6430, 0x3f933fa4e6cc3069, 0x40c15aa8f8ee0778,
        0x3fa73b1e1259789e, 0xc0b7c6ead32e43c0, 0x40a7531f8eda6678, 0x40ac98ea6187091b,
        0xc0c448c2d85903d9, 0x4090ce5b15fb3fc2, 0x40a817f637d90243, 0x40bf0ed72f45358e,
        0xc0a3a7d75dc31553, 0x40c1842459825368, 0xc0a0603ff43b450e, 0x40cc2577723fdd72,
        0x40a8be22d29695b6, 0x40cd274a2c33662c, 0x0000000000000000, 0x40b1940000000000,
        0x0000000000000000, 0x40b1940000000000, 0x3e57d334cc87f40e, 0x40b1940000000000,
        0x40c5128320468702, 0x40aeb051063d0519, 0xc0b43350f6875e17, 0xc09ddaddcab47988,
        0xc07f67ef89ac890e, 0x40b32dbc7d59f9ca, 0xc0b35b6ade886b46, 0x40bbfe9dc4b62a40,
        0x40c5605975eb2ff6, 0x40b6cd575a68a08a, 0xc090b7be1d08a53c, 0x4063ade005554c60,
    ];
    #[rustfmt::skip]
    const POLAR_NORTH: [u64; 48] = [
        0x0000000000000000, 0xc0c1940000000000, 0x3d7363c9779e1e1b, 0x40c1940000000000,
        0xbd7363c9779e1e1b, 0x40c1940000000000, 0x0000000000000000, 0x8000000000000000,
        0x0000000000000000, 0xc0d1940000000000, 0x0000000000000000, 0x0000000000000000,
        0xbd8363c9779e1e1b, 0x40d1940000000000, 0x3ebd4821ce8e27ad, 0x3fb99999998940e4,
        0xbfd41b282493c81f, 0x40d193f9998e19e5, 0x40b0a5abe31426c3, 0xc0b05beecf8844e6,
        0xc0c6d5abe5d241ac, 0x40ba5dfffffffffd, 0x40a7700000000000, 0xbd49da61f4d2d2ce,
        0xc0a25c0000000000, 0xbd444066551c9c99, 0xc0a5605281cecfac, 0x40bd5d8a7cc4400d,
        0xbd90287d3903c3c1, 0x40c3880000000000, 0x40886b559afa149e, 0xc0b14fa2880e6c0f,
        0x40886b559afa14ae, 0xc0b14fa2880e6c0e, 0xc0a25080343b8f81, 0x40c9f773cc15a215,
        0x40bf62d859daef40, 0x40c2b3c71be6cae4, 0xc0bf62d859daef3c, 0xc0c2b3c71be6cae4,
        0x40651b8eb1db1a3a, 0xc0b00edf929a3a9b, 0xc0b27e0757e2213d, 0xc0953af566eb9b7c,
        0x40b74da9b94dd9fb, 0x40c533d64a9e73c3, 0x402f7368c0c2b469, 0xc0c198fe3e5309ae,
    ];
    #[rustfmt::skip]
    const POLAR_SOUTH: [u64; 48] = [
        0x0000000000000000, 0x40c1940000000000, 0x3d7363c9779e1e1b, 0xc0c1940000000000,
        0xbd7363c9779e1e1b, 0xc0c1940000000000, 0x0000000000000000, 0x40d1940000000000,
        0x0000000000000000, 0x0000000000000000, 0x3d8363c9779e1e1b, 0xc0d1940000000000,
        0x8000000000000000, 0x8000000000000000, 0x3fd41b282493c81f, 0xc0d193f9998e19e5,
        0xbebd4821ce8e27ad, 0xbfb99999998940e4, 0x40c0c06b1761ef4e, 0x40c076378a23e712,
        0xc0ae723a87c3023b, 0xc0a193fffffffffe, 0x40cd4c0000000000, 0x3d70287d3903c3c1,
        0xc0ce910000000000, 0x3d70dbbcacfa8a88, 0xc0aab86722428397, 0xc0c25a768dfaa808,
        0xbd89da61f4d2d2ce, 0xc0bf400000000000, 0x40a25080343b8f76, 0x40c9f773cc15a216,
        0x40a25080343b8f83, 0x40c9f773cc15a215, 0xc0886b559afa14ac, 0xc0b14fa2880e6c0e,
        0x40ab9ea9e8ac2eb3, 0xc0b0753e936eeffc, 0xc0ab9ea9e8ac2eb0, 0x40b0753e936eeffc,
        0x4081cf2c6f919d6e, 0x40cb18fae78c886e, 0xc0c88bb8b481cef4, 0x40ac2e1a22bbcb15,
        0x40a51eaf7c8ce926, 0xc0b33740df92859a, 0x402f61897ab89cb6, 0x40c18efe3f5291c1,
    ];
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
