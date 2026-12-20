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
#[path = "projection_tests.rs"]
mod tests;
