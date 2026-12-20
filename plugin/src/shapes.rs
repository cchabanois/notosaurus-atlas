//! Shapes: a polygon with its holes (its rings, the outer one first: an elevation class's, a
//! veil with an enclave left out) as a path's pieces on the page, each ring as `rings` draws it
//! (map-clip's shape-paths)

use crate::P;
use crate::calc::x_range;
use crate::cbor::Reader;
use crate::clip::{Side, moved, turned, world_side};
use crate::map::{Map, Plane};
use crate::projection::grid_thinned;

/// A polygon `shapes` draws: its box or none (b), its rings, the outer one first (r)
pub(crate) struct Shape {
    pub(crate) b: Option<[f64; 4]>,
    pub(crate) rings: Vec<Vec<P>>,
}

impl Shape {
    pub(crate) fn read(r: &mut Reader) -> Result<Self, String> {
        let mut shape = Self {
            b: None,
            rings: Vec::new(),
        };
        r.dict("a shape has no", |key, r| {
            match key {
                "b" => shape.b = r.bounds()?,
                "r" => shape.rings = r.lines()?,
                _ => return Ok(false),
            }
            Ok(true)
        })?;
        Ok(shape)
    }
}

impl Map {
    /// A polygon's rings (map-clip's `shape-paths`): on the page, for one path filled even-odd,
    /// each copy of it seen (a turn east or west; on Equal Earth, its parts either side of the
    /// 180th meridian) its own rings, none when nothing of it is; `b` its box or none (then its
    /// outer ring's points give its sides: none, refused). Its points first thinned on the atlas's
    /// grid, then cut to the frame only when it crosses it
    pub(crate) fn shape_paths(&self, rings: &[Vec<P>], b: Option<[f64; 4]>) -> Result<Vec<Vec<Vec<P>>>, String> {
        // (a ring thinned on the atlas's grid by a cell of the page: as `before`, on any
        // projection, a fill's edge needing no finer)
        let rings: Vec<Vec<P>> = rings
            .iter()
            .map(|r| grid_thinned(r, 2.0 * self.clip.before_cell))
            .collect();
        let (x0, x1) = match b {
            Some(b) => (b[0], b[2]),
            None => rings
                .first()
                .and_then(|first| x_range(first))
                .ok_or("a shape without a box has no points")?,
        };
        let edge = self.clip.edge;
        let sides: &[Side] = if !self.clip.world_edge || (x0 >= -edge && x1 <= edge) {
            &[Side::Whole]
        } else {
            &[Side::In, Side::West, Side::East]
        };
        let plane = self.projection.plane != Plane::Flat;
        let mut out = Vec::new();
        for &which in sides {
            for d in self.copies(b) {
                let mut pieces = Vec::new();
                for (i, points) in rings.iter().enumerate() {
                    let points = world_side(points, which, edge);
                    let kept = if points.len() < 3 {
                        Vec::new()
                    } else if plane {
                        let before;
                        let points: &[P] = if self.clip.antipode.is_some() {
                            before = self.before(&points);
                            &before
                        } else {
                            &points
                        };
                        self.thinned(&self.clipped(&self.projection.flats(&self.projection.densified(points, true)?)))
                    } else {
                        let inside = b.is_some_and(|b| which == Side::Whole && self.holds(turned(b, d)));
                        let moved = moved(&points, d);
                        if inside {
                            self.thinned(&moved)
                        } else {
                            self.thinned(&self.clipped(&moved))
                        }
                    };
                    if kept.len() >= 3 {
                        pieces.push(kept);
                    } else if i == 0 {
                        break;
                    }
                }
                if !pieces.is_empty() {
                    out.push(pieces);
                }
            }
        }
        Ok(out)
    }
}
