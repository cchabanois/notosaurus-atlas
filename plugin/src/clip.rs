//! The page: rings cut to the frame, put on the page and thinned, wrapped round the 180th
//! meridian, copied a turn east or west (map-clip)

use crate::calc::{max2, min2};
use crate::map::{Map, Plane};
use crate::{P, PT};

impl Map {
    /// map-clip's thinned: on the page, one a cell for each run in it. A length as Typst keeps
    /// it: its raw value, a point 127 of them (`unit`, a length per atlas unit, raw); in points
    /// (`x / 1pt`) its raw value divided by 127, as Typst divides it
    pub(crate) fn thinned(&self, points: &[P]) -> Vec<P> {
        let (k, x0, y0, unit, step) = (self.k, self.x0, self.y0, self.unit, self.step);
        let mut kept: Vec<P> = Vec::new();
        let mut cell: Option<(f64, f64)> = None;
        for &(qx, qy) in points {
            let (x, y) = ((qx * k - x0) * unit, (y0 - qy) * unit);
            let (xp, yp) = (x / PT, y / PT);
            let here = ((xp / step).floor(), (yp / step).floor());
            if cell != Some(here) {
                kept.push((x, y));
                cell = Some(here);
            } else {
                let last = kept.last_mut().unwrap();
                let (lx, ly) = (last.0 / PT, last.1 / PT);
                if xp < lx || (xp == lx && yp < ly) {
                    *last = (x, y);
                }
            }
        }
        kept
    }

    pub(crate) fn clipped(&self, points: &[P]) -> Vec<P> {
        let mut p = cut(points, 0, self.fx0, true);
        if !p.is_empty() {
            p = cut(&p, 0, self.fx1, false);
        }
        if !p.is_empty() {
            p = cut(&p, 1, self.fy0, true);
        }
        if !p.is_empty() {
            p = cut(&p, 1, self.fy1, false);
        }
        p
    }

    /// map-clip's wrapped: on Equal Earth, a ring beyond the 180th meridian cut there, its part
    /// beyond moved round; none: the ring itself
    pub(crate) fn wrapped(&self, points: &[P]) -> Option<Vec<Vec<P>>> {
        if !self.world_edge || points.is_empty() {
            return None;
        }
        let edge = self.edge;
        let (mut lo, mut hi) = (points[0].0, points[0].0);
        for &(x, _) in &points[1..] {
            lo = min2(lo, x);
            hi = max2(hi, x);
        }
        if lo >= -edge && hi <= edge {
            return None;
        }
        let mut inner = cut(points, 0, -edge, true);
        if !inner.is_empty() {
            inner = cut(&inner, 0, edge, false);
        }
        let west = moved(&cut(points, 0, edge, true), -2.0 * edge);
        let east = moved(&cut(points, 0, -edge, false), 2.0 * edge);
        Some([inner, west, east].into_iter().filter(|p| p.len() >= 3).collect())
    }

    /// geometry.typ's copies
    pub(crate) fn copies(&self, b: Option<[f64; 4]>) -> Vec<f64> {
        if self.plane != Plane::Flat {
            return vec![0.0];
        }
        self.spans
            .iter()
            .copied()
            .filter(|d| match b {
                None => true,
                Some(b) => b[2] + d >= self.fx0 && b[0] + d <= self.fx1 && b[3] >= self.fy0 && b[1] <= self.fy1,
            })
            .collect()
    }
}

/// map-clip's cut: a ring cut to one side of the frame (Sutherland-Hodgman)
pub(crate) fn cut(points: &[P], axis: usize, bound: f64, low: bool) -> Vec<P> {
    let n = points.len();
    let mut out = Vec::with_capacity(n + 4);
    let get = |p: P| if axis == 0 { p.0 } else { p.1 };
    let at = |a: P, b: P| {
        if axis == 0 {
            (bound, a.1 + (b.1 - a.1) * (bound - a.0) / (b.0 - a.0))
        } else {
            (a.0 + (b.0 - a.0) * (bound - a.1) / (b.1 - a.1), bound)
        }
    };
    for i in 0..n {
        let b = points[i];
        let a = points[(i + n - 1) % n];
        let (va, vb) = (get(a), get(b));
        let (in_a, in_b) = if low {
            (va >= bound, vb >= bound)
        } else {
            (va <= bound, vb <= bound)
        };
        if in_b {
            if !in_a {
                out.push(at(a, b));
            }
            out.push(b);
        } else if in_a {
            out.push(at(a, b));
        }
    }
    out
}

pub(crate) fn moved(points: &[P], d: f64) -> Vec<P> {
    if d == 0.0 {
        return points.to_vec();
    }
    points.iter().map(|&(x, y)| (x + d, y)).collect()
}
