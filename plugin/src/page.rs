//! The atlas's points on the page: one by one (map-page's page, on a plane), a shape's all on one
//! side of the world (shape-page), within the frame or not (map-projection's inside), where a
//! name goes (place-of, river-place)

use crate::P;
use crate::clip::moved;
use crate::map::{Map, Plane};

impl Map {
    /// map-page's page on a plane: through the projection, on the page (raw)
    pub(crate) fn pages(&self, points: &[P]) -> Vec<P> {
        self.flats(points).into_iter().map(|q| self.on_page(q)).collect()
    }

    /// map-page's shape-page: a shape's points on the page; but on a plane, all on one side of
    /// the world (the turn putting its middle nearest the frame's): a line or an outline across
    /// the 180th meridian never split in two (the turns, `spans`: none, refused)
    pub(crate) fn shape_page(&self, points: &[P]) -> Result<Vec<P>, String> {
        if self.plane != Plane::Flat || points.is_empty() {
            return Ok(self.pages(points));
        }
        let (mut lo, mut hi) = (points[0].0, points[0].0);
        for &(x, _) in &points[1..] {
            if x < lo {
                lo = x;
            }
            if x > hi {
                hi = x;
            }
        }
        let mid = (lo + hi) / 2.0;
        let middle = (self.left + self.right) / 2.0;
        // (the first of the nearest: Typst's sort keeps their order)
        let Some((&first, rest)) = self.spans.split_first() else {
            return Err("config: no spans, not even 0".into());
        };
        let mut d = first;
        for &e in rest {
            if (mid + e - middle).abs() < (mid + d - middle).abs() {
                d = e;
            }
        }
        Ok(points.iter().map(|&(x, y)| self.on_page((x + d, y))).collect())
    }

    /// map-projection's inside: a point of the atlas within the frame (as drawn, on a plane)
    pub(crate) fn inside(&self, points: &[P]) -> Vec<bool> {
        let seen = if self.plane != Plane::Flat {
            self.flats(points)
        } else {
            points.to_vec()
        };
        seen.iter()
            .map(|&(x, y)| x >= self.left && x <= self.right && y >= self.bottom && y <= self.top)
            .collect()
    }

    /// map-page's place-of: where a name goes, of a region's, relief's or water's places (`at`):
    /// the first in the frame nearest its middle, a turn east or west too
    pub(crate) fn place_of(&self, at: &[P]) -> Option<P> {
        let found: Vec<P> = self.spans.iter().flat_map(|&d| moved(at, d)).collect();
        let within = self.inside(&found);
        let found: Vec<P> = found
            .into_iter()
            .zip(within)
            .filter(|(_, i)| *i)
            .map(|(q, _)| q)
            .collect();
        if found.is_empty() {
            return None;
        }
        let seen = if self.plane != Plane::Flat {
            self.flats(&found)
        } else {
            found.iter().map(|&(x, y)| (x * self.k, y)).collect()
        };
        let off = |(x, y): P| (x - self.cx).abs() / self.w + (y - self.cy).abs() / self.h;
        let mut best = 0;
        for i in 1..found.len() {
            if off(seen[i]) < off(seen[best]) {
                best = i;
            }
        }
        Some(found[best])
    }

    /// map-page's river-place: a river's middle point within the frame (of its runs in it, a
    /// turn east or west too; on a plane, of its points)
    pub(crate) fn river_place(&self, lines: &[Vec<P>]) -> Option<P> {
        let pts: Vec<P> = if self.plane != Plane::Flat {
            lines.concat()
        } else {
            let mut out = Vec::new();
            for &d in &self.spans {
                for p in lines {
                    for run in self.runs(&moved(p, d)) {
                        out.extend(run);
                    }
                }
            }
            out
        };
        let within = self.inside(&pts);
        let pts: Vec<P> = pts
            .into_iter()
            .zip(within)
            .filter(|(_, i)| *i)
            .map(|(q, _)| q)
            .collect();
        if pts.is_empty() { None } else { Some(pts[pts.len() / 2]) }
    }
}
