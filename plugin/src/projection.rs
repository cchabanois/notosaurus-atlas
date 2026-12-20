//! The projection: a long side cut every degree, a curved plane's ring thinned, points on the
//! projection's plane (map-projection, plane-of)

use crate::P;
use crate::calc::{max2, min2, pow_int, round0};
use crate::map::{Map, Plane, Projection};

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
    /// the first too, a ring's)
    pub(crate) fn densified(&self, points: &[P], closed: bool) -> Vec<P> {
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
            let mut j = 1.0;
            while j < n {
                out.push((a.0 + (b.0 - a.0) * j / n, a.1 + (b.1 - a.1) * j / n));
                j += 1.0;
            }
            out.push(b);
        }
        out
    }
}

impl Map {
    /// map-clip's before: a curved plane's ring thinned on the atlas's grid; none round the
    /// antipode
    pub(crate) fn before(&self, points: &[P]) -> Vec<P> {
        if !self.curved {
            return points.to_vec();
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
                return Vec::new();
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
        kept
    }
}
