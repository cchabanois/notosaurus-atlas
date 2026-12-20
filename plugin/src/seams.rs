//! The seams: a ring's sides along the 180th meridian or round the pole, drawn as no border
//! (geometry.typ's meridian-sides and seam-side, once)

use crate::P;
use crate::calc::{max2, min2};
use crate::map::Map;

impl Map {
    /// A point's x on the 180th meridian, east or west, within a hundredth of a degree (frame.typ's
    /// `edge`, 180 * s)
    fn on_meridian(&self, x: f64) -> bool {
        (x.abs() - 180.0 * self.projection.s).abs() <= 0.01 * self.projection.s
    }

    /// A ring's sides along the 180th meridian, each its lowest and highest y, after `out`'s:
    /// those of no length left out
    pub(crate) fn meridian_sides<'r>(&self, rings: impl Iterator<Item = &'r [P]>, out: &mut Vec<P>) {
        for points in rings {
            let n = points.len();
            for i in 0..n {
                let (a, b) = (points[i], points[(i + 1) % n]);
                if self.on_meridian(a.0) && self.on_meridian(b.0) && a.1 != b.1 {
                    out.push((min2(a.1, b.1), max2(a.1, b.1)));
                }
            }
        }
    }

    /// A side from `a` to `b` a seam: along the 180th meridian, its length covered by two of the
    /// sides along it (`sides`, its own and another ring's), or round the pole on a polar map
    fn seam_side(&self, a: P, b: P, sides: &[P]) -> bool {
        let side = (min2(a.1, b.1), max2(a.1, b.1));
        (self.on_meridian(a.0)
            && self.on_meridian(b.0)
            && side.0 < side.1
            && sides.iter().filter(|(lo, hi)| *lo < side.1 && side.0 < *hi).count() >= 2)
            || (self.clip.pole
                && self.projection.sign * a.1 >= 89.9 * self.projection.s
                && self.projection.sign * b.1 >= 89.9 * self.projection.s)
    }

    /// A ring's seams (one-ring's, once): each one's index, the side from that point to the next
    pub(crate) fn seams(&self, points: &[P], sides: &[P]) -> Vec<usize> {
        let n = points.len();
        (0..n)
            .filter(|&i| self.seam_side(points[i], points[(i + 1) % n], sides))
            .collect()
    }
}

/// A ring's sides but its seams (`seams`, each seam's index: the side from that point to the next),
/// as lines (one-ring's unseamed, once), each run from one seam to the next; the last on into the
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testing::{deg, flat_map};

    fn sides_of(map: &Map, rings: &[&[P]]) -> Vec<P> {
        let mut sides = Vec::new();
        map.meridian_sides(rings.iter().copied(), &mut sides);
        sides
    }

    #[test]
    fn meridian_sides_found() {
        let m = flat_map();
        // (a side along the meridian, east or west, within a hundredth of a degree; one along it
        // of no length, or across it, none)
        let ring = deg(&[
            (170.0, 0.0),
            (179.995, 0.0),
            (180.0, 10.0),
            (180.0, 10.0),
            (-180.0, 20.0),
        ]);
        assert_eq!(sides_of(&m, &[&ring]), deg(&[(0.0, 10.0), (10.0, 20.0)]));
        let west = deg(&[(-180.0, 10.0), (-170.0, 10.0), (-180.0, 0.0)]);
        assert_eq!(sides_of(&m, &[&west]), deg(&[(0.0, 10.0)]));
        let off = deg(&[(179.98, 0.0), (179.98, 10.0), (170.0, 0.0)]);
        assert!(sides_of(&m, &[&off]).is_empty());
    }

    /// Two rings either side of the 180th meridian: their sides along it seams, each covered by
    /// the other's
    #[test]
    fn seams_shared_along_the_meridian() {
        let m = flat_map();
        let east = deg(&[(170.0, 0.0), (180.0, 0.0), (180.0, 10.0), (170.0, 10.0)]);
        let west = deg(&[(-180.0, 0.0), (-170.0, 0.0), (-170.0, 10.0), (-180.0, 10.0)]);
        let group = sides_of(&m, &[&east, &west]);
        assert_eq!(m.seams(&east, &group), [1]);
        assert_eq!(m.seams(&west, &group), [3]);
        // (its own side alone: no seam, the meridian the ring's own border)
        assert!(m.seams(&east, &sides_of(&m, &[&east])).is_empty());
        // (the seam at the first side, at the last, two one after the other)
        let first = deg(&[(180.0, 0.0), (180.0, 10.0), (170.0, 10.0), (170.0, 0.0)]);
        assert_eq!(m.seams(&first, &group), [0]);
        let last = deg(&[(180.0, 10.0), (170.0, 10.0), (170.0, 0.0), (180.0, 0.0)]);
        assert_eq!(m.seams(&last, &group), [3]);
        let two = deg(&[(180.0, 0.0), (180.0, 5.0), (180.0, 10.0), (170.0, 10.0)]);
        assert_eq!(m.seams(&two, &group), [0, 1]);
        // (along the meridian beyond what the other covers: no seam)
        let beyond = deg(&[(180.0, 20.0), (180.0, 30.0), (170.0, 30.0)]);
        assert!(m.seams(&beyond, &sides_of(&m, &[&beyond, &east, &west])).is_empty());
    }

    #[test]
    fn seams_round_the_pole() {
        let mut m = flat_map();
        let ring = deg(&[(0.0, 80.0), (90.0, 89.95), (-90.0, 90.0), (-90.0, 85.0)]);
        assert!(m.seams(&ring, &[]).is_empty());
        m.clip.pole = true;
        assert_eq!(m.seams(&ring, &[]), [1]);
        // (the south pole's: its sign)
        m.projection.sign = -1.0;
        assert!(m.seams(&ring, &[]).is_empty());
        let south: Vec<P> = ring.iter().map(|&(x, y)| (x, -y)).collect();
        assert_eq!(m.seams(&south, &[]), [1]);
    }

    #[test]
    fn unseamed_runs_between_seams() {
        let p = deg(&[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]);
        let (p0, p1, p2, p3) = (p[0], p[1], p[2], p[3]);
        // (one seam: the run from it round to it, through the start)
        assert_eq!(unseamed(&p, &[1]), [vec![p2, p3, p0, p1]]);
        // (the first side a seam; the last)
        assert_eq!(unseamed(&p, &[0]), [vec![p1, p2, p3, p0]]);
        assert_eq!(unseamed(&p, &[3]), [vec![p0, p1, p2, p3]]);
        // (two one after the other; two apart)
        assert_eq!(unseamed(&p, &[0, 1]), [vec![p2, p3, p0]]);
        assert_eq!(unseamed(&p, &[0, 2]), [vec![p3, p0], vec![p1, p2]]);
        // (every side a seam: nothing; none: the ring closed)
        assert!(unseamed(&p, &[0, 1, 2, 3]).is_empty());
        assert_eq!(unseamed(&p, &[]), [vec![p0, p1, p2, p3, p0]]);
    }
}
