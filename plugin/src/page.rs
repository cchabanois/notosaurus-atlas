//! The atlas's points on the page: one by one (map-page's `page`, on a plane), a shape's all on
//! one side of the world (map-page's `shape-pages`), within the frame or not (map-projection's
//! `insides`), where a name goes (map-page's `places-of`, `river-places`)

use crate::P;
use crate::calc::x_range;
use crate::cbor::Reader;
use crate::clip::moved;
use crate::map::{Map, Plane};

/// How `paged` cuts a shape's sides every degree first (`densify`): not (none), a ring's (`"ring"`:
/// `densified`'s closed, the last point's side to the first too), a line's (`"line"`)
#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Densify {
    No,
    Ring,
    Line,
}

/// A shape `paged` puts on the page: its points (p), each side cut every degree first or not
/// (`densify`)
pub(crate) struct Paged {
    points: Vec<P>,
    densify: Densify,
}

impl Paged {
    pub(crate) fn read(r: &mut Reader) -> Result<Self, String> {
        let mut shape = Self {
            points: Vec::new(),
            densify: Densify::No,
        };
        r.dict("a shape has no", |key, r| {
            match key {
                "p" => shape.points = r.points()?,
                "densify" => {
                    shape.densify = if r.null() {
                        Densify::No
                    } else {
                        match r.text()? {
                            "ring" => Densify::Ring,
                            "line" => Densify::Line,
                            other => {
                                return Err(format!("a shape's densify is \"ring\", \"line\" or none, not {other}"));
                            }
                        }
                    }
                }
                _ => return Ok(false),
            }
            Ok(true)
        })?;
        Ok(shape)
    }
}

/// What `places` places a name of: a region's, relief's or water's places (at), or a river's lines
/// (l)
pub(crate) enum Place {
    At(Vec<P>),
    River(Vec<Vec<P>>),
}

impl Place {
    pub(crate) fn read(r: &mut Reader) -> Result<Self, String> {
        if r.map()? != 1 {
            return Err("a place is (at: ...) or (l: ...)".into());
        }
        match r.text()? {
            "at" => Ok(Place::At(r.points()?)),
            "l" => Ok(Place::River(r.lines()?)),
            other => Err(format!("a place has no {other}")),
        }
    }
}

impl<C> Map<C> {
    /// `paged`'s shape on the page: its sides cut every degree first, as it asks, then
    /// `shape_page`'s
    pub(crate) fn paged(&self, shape: Paged) -> Result<Vec<P>, String> {
        let points = match shape.densify {
            Densify::No => shape.points,
            Densify::Ring => self.projection.densified(&shape.points, true)?,
            Densify::Line => self.projection.densified(&shape.points, false)?,
        };
        self.shape_page(&points)
    }

    /// Points on the page on a plane (map-page's `pages`): through the projection, on the page
    /// (raw)
    pub(crate) fn pages(&self, points: &[P]) -> Vec<P> {
        self.projection
            .flats(points)
            .into_iter()
            .map(|q| self.on_page(q))
            .collect()
    }

    /// A shape's points on the page (map-page's shape-page, once); but on a plane, all on one side
    /// of the world (the turn putting its middle nearest the frame's): a line or an outline across
    /// the 180th meridian never split in two (the turns, `spans`: none, refused)
    pub(crate) fn shape_page(&self, points: &[P]) -> Result<Vec<P>, String> {
        if self.projection.plane != Plane::Flat {
            return Ok(self.pages(points));
        }
        let Some((lo, hi)) = x_range(points) else {
            return Ok(Vec::new());
        };
        let mid = (lo + hi) / 2.0;
        let middle = (self.page.left + self.page.right) / 2.0;
        // (the first of the nearest: Typst's sort keeps their order)
        let Some((&first, rest)) = self.page.spans.split_first() else {
            return Err("config: page: spans is empty, not even 0".into());
        };
        let mut d = first;
        for &e in rest {
            if (mid + e - middle).abs() < (mid + d - middle).abs() {
                d = e;
            }
        }
        Ok(points.iter().map(|&(x, y)| self.on_page((x + d, y))).collect())
    }

    /// Points of the atlas within the frame or not, as drawn, on a plane (map-projection's inside,
    /// once)
    pub(crate) fn inside(&self, points: &[P]) -> Vec<bool> {
        let seen = if self.projection.plane != Plane::Flat {
            self.projection.flats(points)
        } else {
            points.to_vec()
        };
        seen.iter()
            .map(|&(x, y)| {
                let page = &self.page;
                x >= page.left && x <= page.right && y >= page.bottom && y <= page.top
            })
            .collect()
    }

    /// The points within the frame (`inside`), in their order
    fn framed(&self, points: Vec<P>) -> Vec<P> {
        let within = self.inside(&points);
        points
            .into_iter()
            .zip(within)
            .filter(|(_, i)| *i)
            .map(|(q, _)| q)
            .collect()
    }

    /// Where a name goes (map-page's `places-of`), of a region's, relief's or water's places (`at`):
    /// the first in the frame nearest its middle, a turn east or west too
    pub(crate) fn place_of(&self, at: &[P]) -> Option<P> {
        let mut found: Vec<P> = Vec::with_capacity(at.len() * self.page.spans.len());
        for &d in &self.page.spans {
            found.extend_from_slice(&moved(at, d));
        }
        let found = self.framed(found);
        if found.is_empty() {
            return None;
        }
        let seen = if self.projection.plane != Plane::Flat {
            self.projection.flats(&found)
        } else {
            found.iter().map(|&(x, y)| (x * self.page.x_scale, y)).collect()
        };
        let page = &self.page;
        let off = |(x, y): P| (x - page.cx).abs() / page.w + (y - page.cy).abs() / page.h;
        let mut best = 0;
        for i in 1..found.len() {
            if off(seen[i]) < off(seen[best]) {
                best = i;
            }
        }
        Some(found[best])
    }
}

impl Map {
    /// Where a name goes (`place_of`, `river_place`), or none
    pub(crate) fn place(&self, place: &Place) -> Option<P> {
        match place {
            Place::At(at) => self.place_of(at),
            Place::River(lines) => self.river_place(lines),
        }
    }

    /// Where a river's name goes (map-page's river-place, once): its middle point within the
    /// frame (of its runs in it, a turn east or west too; on a plane, of its points)
    pub(crate) fn river_place(&self, lines: &[Vec<P>]) -> Option<P> {
        let pts = self.framed(if self.projection.plane != Plane::Flat {
            lines.concat()
        } else {
            self.turned_runs(lines).concat()
        });
        if pts.is_empty() { None } else { Some(pts[pts.len() / 2]) }
    }
}
