//! Points on land: a point within rings (geometry.typ's `within-rings`; its on-land, once), a
//! name's spots on its country's land (map-page's `spots-on-land`, place-names' search once: its
//! corners and its sides' middles back on the atlas, a curved plane's through its inverse)

use crate::P;
use crate::calc::range;
use crate::cbor::Reader;
use crate::map::Map;

/// Rings of the atlas, each with its lowest and highest y: a point above or below one crosses
/// none of its sides (their test compares y alone, exactly)
pub(crate) struct Rings(Vec<(Vec<P>, f64, f64)>);

impl Rings {
    pub(crate) fn new(rings: Vec<Vec<P>>) -> Self {
        Self(
            rings
                .into_iter()
                .map(|ring| {
                    let (lo, hi) = range((f64::INFINITY, f64::NEG_INFINITY), ring.iter().map(|q| q.1));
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
    /// A name's spots (each its top left on the page, raw; `w`, `h` its size) on its land: its
    /// corners and its sides' middles back on the atlas, each within one of the rings (on a frame
    /// across the 180th meridian, a turn east or west too; on a curved plane, always)
    pub(crate) fn on_land(&self, rings: &Rings, w: f64, h: f64, spots: &[P]) -> Vec<bool> {
        let full = self.clip.full;
        let curved_turns = [0.0, full, -full];
        let turns: &[f64] = if self.clip.curved {
            &curved_turns
        } else {
            &self.page.spans
        };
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
    use crate::testing::flat_map;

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
        (m.page.unit, m.page.cx, m.page.cy, m.page.w, m.page.h) = (1.0, 0.0, 0.0, 100.0, 100.0);
        let rings = Rings::new(vec![vec![(0.0, 0.0), (40.0, 0.0), (40.0, 40.0), (0.0, 40.0)]]);
        // (a spot's top left (ax, ay) on the page: (ax - 50, 50 - ay) on the atlas)
        let spots = [(60.0, 20.0), (60.0, 5.0), (80.0, 20.0), (40.0, 20.0)];
        assert_eq!(m.on_land(&rings, 10.0, 10.0, &spots), vec![true, false, false, false]);
        // (across the 180th meridian: a turn east or west too)
        m.page.spans = vec![0.0, 3600.0];
        let far = Rings::new(vec![vec![(3600.0, 0.0), (3640.0, 0.0), (3640.0, 40.0), (3600.0, 40.0)]]);
        assert_eq!(m.on_land(&far, 10.0, 10.0, &[(60.0, 20.0)]), vec![false]);
        m.page.spans = vec![0.0, -3600.0];
        assert_eq!(m.on_land(&far, 10.0, 10.0, &[(60.0, 20.0)]), vec![true]);
    }
}
