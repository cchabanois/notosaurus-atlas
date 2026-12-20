//! Points on land: a point within rings (geometry.typ's on-land, once), a name's spots on its
//! country's land (place-names' search: its corners and its sides' middles back on the atlas, a
//! curved plane's through its inverse, plane-of's unflat)

use crate::P;
use crate::calc::{max2, min2, pow_int};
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
