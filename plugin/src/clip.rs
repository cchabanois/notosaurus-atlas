//! The page: rings cut to the frame, put on the page and thinned, wrapped round the 180th
//! meridian, copied a turn east or west (map-clip's, once)

use std::borrow::Cow;

use crate::calc::x_range;
use crate::map::{Map, Plane};
use crate::{P, PT};

impl Map {
    /// Points on the page, thinned: one a cell for each run in it (map-clip's thinned, once). A
    /// length as Typst keeps it: its raw value, a point 127 of them (`unit`, a length per atlas
    /// unit, raw); in points (`x / 1pt`) its raw value divided by 127, as Typst divides it
    pub(crate) fn thinned(&self, points: &[P]) -> Vec<P> {
        let step = self.clip.step;
        let mut kept: Vec<P> = Vec::new();
        let mut cell: Option<(f64, f64)> = None;
        for &q in points {
            let (x, y) = self.on_page(q);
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

    /// A ring cut to the frame (a little beyond), side after side, each cut into the buffer the
    /// one before read from (map-clip's clipped, once)
    pub(crate) fn clipped(&self, points: &[P]) -> Vec<P> {
        let mut p = cut(points, 0, self.clip.fx0, true);
        let mut spare = Vec::new();
        for (axis, bound, low) in [
            (0, self.clip.fx1, false),
            (1, self.clip.fy0, true),
            (1, self.clip.fy1, false),
        ] {
            if p.is_empty() {
                break;
            }
            cut_into(&p, axis, bound, low, &mut spare);
            std::mem::swap(&mut p, &mut spare);
        }
        p
    }

    /// On Equal Earth, a ring beyond the 180th meridian cut there, its part beyond moved round
    /// (map-clip's wrapped, once); none: the ring itself
    pub(crate) fn wrapped(&self, points: &[P]) -> Option<Vec<Vec<P>>> {
        if !self.clip.world_edge {
            return None;
        }
        let edge = self.clip.edge;
        let (lo, hi) = x_range(points)?;
        if lo >= -edge && hi <= edge {
            return None;
        }
        Some(
            [Side::In, Side::West, Side::East]
                .into_iter()
                .map(|which| world_side(points, which, edge).into_owned())
                .filter(|p| p.len() >= 3)
                .collect(),
        )
    }

    /// The turns a shape is seen at (`spans`: on a plane, none but its own), each where its box
    /// (none: wherever it is) meets the frame
    pub(crate) fn copies(&self, b: Option<[f64; 4]>) -> Vec<f64> {
        if self.projection.plane != Plane::Flat {
            return vec![0.0];
        }
        self.page
            .spans
            .iter()
            .copied()
            .filter(|&d| b.is_none_or(|b| self.meets(turned(b, d))))
            .collect()
    }
}

/// A side of the 180th meridian, on Equal Earth (`world_side`)
#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Side {
    /// The ring itself
    Whole,
    /// Its part within the world
    In,
    /// Its part beyond the meridian east, moved a turn west
    West,
    /// Its part beyond the meridian west, moved a turn east
    East,
}

/// A ring on one side of the 180th meridian (`edge`, in atlas units, either way), the part beyond
/// it moved round (`wrapped`'s parts)
pub(crate) fn world_side(points: &[P], which: Side, edge: f64) -> Cow<'_, [P]> {
    match which {
        Side::Whole => Cow::Borrowed(points),
        Side::In => {
            let inner = cut(points, 0, -edge, true);
            Cow::Owned(if !inner.is_empty() {
                cut(&inner, 0, edge, false)
            } else {
                inner
            })
        }
        Side::West => Cow::Owned(moved(&cut(points, 0, edge, true), -2.0 * edge).into_owned()),
        Side::East => Cow::Owned(moved(&cut(points, 0, -edge, false), 2.0 * edge).into_owned()),
    }
}

/// A ring cut to one side of the frame (Sutherland-Hodgman: map-clip's cut, once)
pub(crate) fn cut(points: &[P], axis: usize, bound: f64, low: bool) -> Vec<P> {
    let mut out = Vec::new();
    cut_into(points, axis, bound, low, &mut out);
    out
}

/// `cut`, into `out` (emptied first: a buffer used again)
fn cut_into(points: &[P], axis: usize, bound: f64, low: bool, out: &mut Vec<P>) {
    let n = points.len();
    out.clear();
    out.reserve(n + 4);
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
}

/// Points moved `d` east (a turn east or west); by nothing, the points themselves (a -0 kept: `x +
/// 0` would make it 0)
pub(crate) fn moved(points: &[P], d: f64) -> Cow<'_, [P]> {
    if d == 0.0 {
        return Cow::Borrowed(points);
    }
    Cow::Owned(points.iter().map(|&(x, y)| (x + d, y)).collect())
}

/// A box (x0, y0, x1, y1) moved `d` east
pub(crate) fn turned(b: [f64; 4], d: f64) -> [f64; 4] {
    [b[0] + d, b[1], b[2] + d, b[3]]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::PT;
    use crate::testing::{S, flat_map};

    const SQUARE: [P; 4] = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)];

    #[test]
    fn cut_inside_outside_across() {
        assert_eq!(cut(&SQUARE, 0, -1.0, true), SQUARE);
        assert_eq!(cut(&SQUARE, 1, 11.0, false), SQUARE);
        assert!(cut(&SQUARE, 0, 11.0, true).is_empty());
        assert!(cut(&SQUARE, 1, -1.0, false).is_empty());
        // (across: where each side crosses the bound, in the ring's order)
        assert_eq!(
            cut(&SQUARE, 0, 5.0, true),
            [(5.0, 0.0), (10.0, 0.0), (10.0, 10.0), (5.0, 10.0)]
        );
        assert_eq!(
            cut(&SQUARE, 0, 5.0, false),
            [(0.0, 0.0), (5.0, 0.0), (5.0, 10.0), (0.0, 10.0)]
        );
        assert_eq!(
            cut(&SQUARE, 1, 4.0, true),
            [(0.0, 4.0), (10.0, 4.0), (10.0, 10.0), (0.0, 10.0)]
        );
        assert_eq!(
            cut(&SQUARE, 1, 4.0, false),
            [(0.0, 4.0), (0.0, 0.0), (10.0, 0.0), (10.0, 4.0)]
        );
    }

    #[test]
    fn cut_on_the_bound() {
        // (a point on the bound within, both ways (>= and <=): kept, the side leaving from it cut
        // there again, the same point twice)
        let triangle = [(5.0, 0.0), (0.0, 5.0), (5.0, 10.0)];
        assert_eq!(
            cut(&triangle, 0, 5.0, true),
            [(5.0, 0.0), (5.0, 0.0), (5.0, 10.0), (5.0, 10.0)]
        );
        assert_eq!(cut(&triangle, 0, 5.0, false), triangle);
        assert_eq!(cut(&SQUARE, 0, 10.0, false), SQUARE);
        assert_eq!(
            cut(&SQUARE, 0, 10.0, true),
            [(10.0, 0.0), (10.0, 0.0), (10.0, 10.0), (10.0, 10.0)]
        );
    }

    #[test]
    fn cut_fewer_than_three() {
        assert!(cut(&[], 0, 0.0, true).is_empty());
        assert_eq!(cut(&[(1.0, 1.0)], 0, 0.0, true), [(1.0, 1.0)]);
        assert!(cut(&[(1.0, 1.0)], 0, 2.0, true).is_empty());
        // (two points: the side there and the side back, each cut)
        assert_eq!(
            cut(&[(0.0, 0.0), (10.0, 0.0)], 0, 5.0, true),
            [(5.0, 0.0), (5.0, 0.0), (10.0, 0.0)]
        );
    }

    #[test]
    fn clipped_to_the_frame() {
        let mut m = flat_map();
        (m.clip.fx0, m.clip.fx1, m.clip.fy0, m.clip.fy1) = (2.0, 8.0, 3.0, 7.0);
        assert_eq!(m.clipped(&SQUARE), [(2.0, 7.0), (2.0, 3.0), (8.0, 3.0), (8.0, 7.0)]);
        let within = [(3.0, 4.0), (5.0, 4.0), (5.0, 6.0)];
        assert_eq!(m.clipped(&within), within);
        assert!(m.clipped(&[(20.0, 20.0), (30.0, 20.0), (30.0, 30.0)]).is_empty());
        assert!(m.clipped(&[]).is_empty());
    }

    #[test]
    fn wrapped_round_the_edge() {
        let mut m = flat_map();
        let edge = m.clip.edge;
        // (not Equal Earth's world: none)
        let across = [
            (edge - 100.0, 0.0),
            (edge + 100.0, 0.0),
            (edge + 100.0, 100.0),
            (edge - 100.0, 100.0),
        ];
        assert!(m.wrapped(&across).is_none());
        m.clip.world_edge = true;
        assert!(m.wrapped(&[]).is_none());
        // (within, or up to the edge exactly: none)
        let up_to = [(edge - 100.0, 0.0), (edge, 0.0), (edge, 100.0), (edge - 100.0, 100.0)];
        assert!(m.wrapped(&up_to).is_none());
        let up_to_west = [
            (-edge, 0.0),
            (-edge + 100.0, 0.0),
            (-edge + 100.0, 100.0),
            (-edge, 100.0),
        ];
        assert!(m.wrapped(&up_to_west).is_none());
        // (across the east edge: the part within, the part beyond moved a turn west; none east)
        let parts = m.wrapped(&across).unwrap();
        assert_eq!(
            parts,
            [
                vec![(edge - 100.0, 0.0), (edge, 0.0), (edge, 100.0), (edge - 100.0, 100.0)],
                vec![
                    (-edge, 0.0),
                    (-edge + 100.0, 0.0),
                    (-edge + 100.0, 100.0),
                    (-edge, 100.0)
                ],
            ]
        );
        // (across the west edge: the part beyond moved a turn east, last)
        let west: Vec<P> = across.iter().map(|&(x, y)| (-x, y)).collect();
        let parts = m.wrapped(&west).unwrap();
        assert_eq!(parts.len(), 2);
        assert!(parts[1].iter().all(|&(x, _)| x >= edge - 100.0 && x <= edge));
        // (beyond it whole: the part moved alone)
        let beyond = [(edge + 10.0, 0.0), (edge + 20.0, 0.0), (edge + 20.0, 10.0)];
        assert_eq!(m.wrapped(&beyond).unwrap(), [moved(&beyond, -2.0 * edge).into_owned()]);
        // (a part of fewer than three points left out: a ring touching beyond by a point)
        let touching = [(edge - 100.0, 0.0), (edge + 100.0, 50.0), (edge - 100.0, 100.0)];
        let parts = m.wrapped(&touching).unwrap();
        assert_eq!(parts.len(), 2);
        assert_eq!(parts[1].len(), 3);
    }

    #[test]
    fn thinned_one_point_a_cell() {
        let mut m = flat_map();
        (m.page.unit, m.clip.step) = (PT, 1.0);
        // (on the page (x, -y) points, raw: a cell a point; in a run in one cell, the least x
        // kept, then the least y on the page: the atlas's greatest)
        let points = [(0.5, 0.5), (0.2, 0.7), (0.2, 0.9), (0.2, 0.8), (1.5, 0.5), (0.3, 0.5)];
        let kept = m.thinned(&points);
        assert_eq!(
            kept,
            [m.on_page((0.2, 0.9)), m.on_page((1.5, 0.5)), m.on_page((0.3, 0.5))]
        );
        assert!(m.thinned(&[]).is_empty());
    }

    #[test]
    fn copies_seen() {
        let mut m = flat_map();
        (m.clip.fx0, m.clip.fx1, m.clip.fy0, m.clip.fy1) = (-100.0, 100.0, -100.0, 100.0);
        m.page.spans = vec![0.0, 360.0 * S, -360.0 * S];
        assert_eq!(m.copies(None), m.page.spans);
        let b = Some([-360.0 * S + 10.0, 0.0, -360.0 * S + 50.0, 10.0]);
        assert_eq!(m.copies(b), [360.0 * S]);
        assert!(m.copies(Some([1000.0, 1000.0, 2000.0, 2000.0])).is_empty());
        let curved = crate::testing::map(crate::testing::projections().remove(1).1);
        assert_eq!(curved.copies(Some([1e9, 1e9, 1e9, 1e9])), [0.0]);
    }

    #[test]
    fn moved_by_nothing() {
        assert!(matches!(moved(&SQUARE, 0.0), Cow::Borrowed(p) if p == SQUARE));
        assert_eq!(*moved(&[(1.0, 2.0)], 3.0), [(4.0, 2.0)]);
        // (-0 kept as it is)
        assert_eq!(moved(&[(-0.0, 1.0)], 0.0)[0].0.to_bits(), (-0.0f64).to_bits());
    }
}
