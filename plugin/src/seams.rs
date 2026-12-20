//! The seams: a ring's sides along the 180th meridian or round the pole, drawn as no border
//! (geometry.typ's meridian-sides and seam-side)

use crate::P;
use crate::calc::{max2, min2};
use crate::map::Map;

impl Map {
    fn on_meridian(&self, x: f64) -> bool {
        (x.abs() - 180.0 * self.s).abs() <= 0.01 * self.s
    }

    /// geometry.typ's meridian-sides
    pub(crate) fn meridian_sides<'r>(&self, rings: impl Iterator<Item = &'r [P]>, out: &mut Vec<P>) {
        let (edge, near) = (180.0 * self.s, 0.01 * self.s);
        for points in rings {
            let n = points.len();
            for i in 0..n {
                let (a, b) = (points[i], points[(i + 1) % n]);
                if ((a.0.abs() - edge).abs() <= near) && ((b.0.abs() - edge).abs() <= near) && a.1 != b.1 {
                    out.push((min2(a.1, b.1), max2(a.1, b.1)));
                }
            }
        }
    }

    /// geometry.typ's seam-side
    fn seam_side(&self, a: P, b: P, sides: &[P]) -> bool {
        let side = (min2(a.1, b.1), max2(a.1, b.1));
        (self.on_meridian(a.0)
            && self.on_meridian(b.0)
            && side.0 < side.1
            && sides.iter().filter(|(lo, hi)| *lo < side.1 && side.0 < *hi).count() >= 2)
            || (self.pole && self.sign * a.1 >= 89.9 * self.s && self.sign * b.1 >= 89.9 * self.s)
    }

    /// one-ring's seams: each side's index
    pub(crate) fn seams(&self, points: &[P], sides: &[P]) -> Vec<usize> {
        let (near, n, edge) = (0.01 * self.s, points.len(), self.edge);
        let mut out = Vec::new();
        for i in 0..n {
            let (a, b) = (points[i], points[(i + 1) % n]);
            let both = (a.0.abs() - edge).abs() <= near && (b.0.abs() - edge).abs() <= near;
            if (self.pole || both) && self.seam_side(a, b, sides) {
                out.push(i);
            }
        }
        out
    }
}

/// one-ring's unseamed: a ring's sides but its seams (`seams`, each seam's index: the side from
/// that point to the next), as lines, each run from one seam to the next; the last on into the
/// first when the ring's start is no seam
pub(crate) fn unseamed(points: &[P], seams: &[usize]) -> Vec<Vec<P>> {
    let mut pieces: Vec<Vec<P>> = vec![vec![points[0]]];
    let n = points.len();
    for i in 0..n {
        let b = points[(i + 1) % n];
        if seams.contains(&i) {
            pieces.push(vec![b]);
        } else {
            pieces.last_mut().unwrap().push(b);
        }
    }
    if pieces.len() > 1 && pieces.last().unwrap().len() >= 2 {
        let mut last = pieces.pop().unwrap();
        last.extend_from_slice(&pieces[0][1..]);
        let mut joined = vec![last];
        joined.extend(pieces.drain(1..));
        pieces = joined;
    }
    pieces.retain(|p| p.len() >= 2);
    pieces
}
