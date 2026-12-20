//! The projection: a long side cut every degree, a curved plane's ring thinned, points on the
//! projection's plane (map-projection, plane-of)

use std::borrow::Cow;

use crate::P;
use crate::calc::{max2, min2, pow_int, round0};
use crate::map::{Map, Plane, Projection};

/// The longest side `densified` cuts, in degrees: ten turns of the world (a side of the atlas's
/// spans one at most, or a turn more seen east or west)
const LONGEST_SIDE: f64 = 3600.0;

impl Projection {
    /// plane-of's flats: points on the projection's plane
    pub(crate) fn flats(&self, points: &[P]) -> Vec<P> {
        let (s, rad, big) = (self.s, self.rad, self.big);
        let mut out = Vec::with_capacity(points.len());
        match self.plane {
            Plane::Earth => {
                let ([a1, a2, a3, a4], mm) = (self.a, self.mm);
                for &(x, y) in points {
                    let t = libm::asin(mm * libm::sin(y / s * rad));
                    let (t2, t6) = (t * t, pow_int(t, 6));
                    out.push((
                        big * x / s * rad * libm::cos(t)
                            / (mm * (a1 + 3.0 * a2 * t2 + t6 * (7.0 * a3 + 9.0 * a4 * t2))),
                        big * t * (a1 + a2 * t2 + t6 * (a3 + a4 * t2)),
                    ));
                }
            }
            Plane::Albers => {
                let (n, c, r0, middle, lon0) = (self.n, self.c, self.r0, self.middle, self.lon0);
                for &(x, y) in points {
                    let d = x / s - lon0;
                    let t = n * (d - 360.0 * round0(d / 360.0)) * rad;
                    let r = max2(0.0, c - 2.0 * n * libm::sin(y / s * rad)).sqrt() / n;
                    out.push((big * r * libm::sin(t), middle * s + big * (r0 - r * libm::cos(t))));
                }
            }
            Plane::Lambert => {
                let (sin1, cos1, middle, lon0) = (self.sin1, self.cos1, self.middle, self.lon0);
                for &(x, y) in points {
                    let d = x / s - lon0;
                    let l = (d - 360.0 * round0(d / 360.0)) * rad;
                    let (sp, cp, cl) = (libm::sin(y / s * rad), libm::cos(y / s * rad), libm::cos(l));
                    let kk = (2.0 / max2(1e-9, 1.0 + sin1 * sp + cos1 * cp * cl)).sqrt();
                    out.push((
                        big * kk * cp * libm::sin(l),
                        middle * s + big * kk * (cos1 * sp - sin1 * cp * cl),
                    ));
                }
            }
            Plane::Polar | Plane::Flat => {
                let sign = self.sign;
                for &(x, y) in points {
                    let (r, a) = (90.0 * s - sign * y, x / s * self.deg);
                    out.push((r * libm::sin(a), -sign * r * libm::cos(a)));
                }
            }
        }
        out
    }

    /// map-projection's densified: a long side cut every degree (`closed`: the last point's to
    /// the first too, a ring's); a side of more than `LONGEST_SIDE` degrees (a point beyond the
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
    /// map-clip's before: a curved plane's ring thinned on the atlas's grid; none round the
    /// antipode; on a plane not curved, the ring itself
    pub(crate) fn before<'p>(&self, points: &'p [P]) -> Cow<'p, [P]> {
        if !self.curved {
            return Cow::Borrowed(points);
        }
        if let Some((ax, ay)) = self.antipode
            && points.len() > 2
        {
            let (mut x0, mut x1, mut y0, mut y1) = (points[0].0, points[0].0, points[0].1, points[0].1);
            for &(x, y) in &points[1..] {
                x0 = min2(x0, x);
                x1 = max2(x1, x);
                y0 = min2(y0, y);
                y1 = max2(y1, y);
            }
            let full = self.full;
            if ay >= y0
                && ay <= y1
                && [-1.0, 0.0, 1.0]
                    .iter()
                    .any(|t| ax + t * full >= x0 && ax + t * full <= x1)
            {
                return Cow::Owned(Vec::new());
            }
        }
        let mut kept = Vec::new();
        let mut cell: Option<(f64, f64)> = None;
        for &(x, y) in points {
            let here = ((x / self.before_cell).floor(), (y / self.before_cell).floor());
            if cell != Some(here) {
                kept.push((x, y));
                cell = Some(here);
            }
        }
        Cow::Owned(kept)
    }
}

#[cfg(test)]
mod tests {
    use std::borrow::Cow;

    use crate::testing::{GRID, S, check_bits, coords, deg, flat_map, projections};

    /// Each projection's points (plane-of's flats) on the grid, to the last bit: the reference,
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
        let closed = map.densified(&ring, true).unwrap();
        assert_eq!(closed.len(), 3 + 3 + 1);
        assert_eq!(
            closed[0],
            (250.0 + (0.0 - 250.0) * 1.0 / 3.0, 50.0 + (0.0 - 50.0) * 1.0 / 3.0)
        );
        assert_eq!(closed[2], ring[0]);
        assert_eq!(closed[3], (0.0 + (250.0 - 0.0) * 1.0 / 3.0, 0.0));
        assert_eq!(*closed.last().unwrap(), ring[2]);
        // (a line: no side from the last back to the first)
        let open = map.densified(&ring, false).unwrap();
        assert_eq!(open.len(), 1 + 3 + 1);
        assert_eq!(open[0], ring[0]);
        assert_eq!(*open.last().unwrap(), ring[2]);
        assert!(map.densified(&[], true).unwrap().is_empty());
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
        map.before_cell = 0.5 * S;
        map.antipode = Some((-170.0 * S, -45.0 * S));
        let around = deg(&[(-175.0, -50.0), (-165.0, -50.0), (-165.0, -40.0), (-175.0, -40.0)]);
        assert!(map.before(&around).is_empty());
        // (a turn east: the same)
        let east = deg(&[(185.0, -50.0), (195.0, -50.0), (195.0, -40.0), (185.0, -40.0)]);
        assert!(map.before(&east).is_empty());
        // (elsewhere: thinned on the grid, one point a cell for each run in it)
        let ring = deg(&[(0.0, 0.0), (0.1, 0.1), (0.2, 0.0), (1.0, 0.0), (1.1, 0.0), (0.0, 0.0)]);
        assert_eq!(map.before(&ring), deg(&[(0.0, 0.0), (1.0, 0.0), (0.0, 0.0)]));
        // (a flat map: as it is)
        map.curved = false;
        assert!(matches!(map.before(&around), Cow::Borrowed(p) if p == around));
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
}
