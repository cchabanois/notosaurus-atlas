//! Shapes: a polygon with its holes (its rings, the outer one first: an elevation class's, a
//! veil with an enclave left out) as a path's pieces on the page, each ring as `ring` draws it
//! (map-clip's shape-paths)

use std::borrow::Cow;

use crate::P;
use crate::cbor::Reader;
use crate::clip::{cut, moved};
use crate::map::{Map, Plane};

#[derive(Clone, Copy, PartialEq)]
enum Side {
    Whole,
    In,
    West,
    East,
}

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
    /// shape-paths' gridded: a ring thinned on the atlas's grid by a cell of the page (as
    /// `before`, on any projection: a fill's edge needs no finer)
    fn gridded(&self, ring: &[P]) -> Vec<P> {
        let fill_cell = 2.0 * self.before_cell;
        let mut kept = Vec::new();
        let mut cell: Option<(f64, f64)> = None;
        for &(x, y) in ring {
            let here = ((x / fill_cell).floor(), (y / fill_cell).floor());
            if cell != Some(here) {
                kept.push((x, y));
                cell = Some(here);
            }
        }
        kept
    }

    /// A ring on one side of the 180th meridian (`which`; whole: the ring itself), the part beyond
    /// it moved round
    fn side<'p>(&self, points: &'p [P], which: Side) -> Cow<'p, [P]> {
        let edge = self.edge;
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

    /// map-clip's shape-paths: a polygon's rings on the page, for one path filled even-odd, each
    /// copy of it seen (a turn east or west; on Equal Earth, its parts either side of the 180th
    /// meridian) its own rings, none when nothing of it is; `b` its box or none (then its outer
    /// ring's points give its sides: none, refused). Its points first thinned on the atlas's
    /// grid, then cut to the frame only when it crosses it
    pub(crate) fn shape_paths(&self, rings: &[Vec<P>], b: Option<[f64; 4]>) -> Result<Vec<Vec<Vec<P>>>, String> {
        let rings: Vec<Vec<P>> = rings.iter().map(|r| self.gridded(r)).collect();
        let (x0, x1) = match b {
            Some(b) => (b[0], b[2]),
            None => {
                let Some((&(lo, _), rest)) = rings.first().and_then(|first| first.split_first()) else {
                    return Err("a shape without a box has no points".into());
                };
                let (mut lo, mut hi) = (lo, lo);
                for &(x, _) in rest {
                    if x < lo {
                        lo = x;
                    }
                    if x > hi {
                        hi = x;
                    }
                }
                (lo, hi)
            }
        };
        let edge = self.edge;
        let sides: &[Side] = if !self.world_edge || (x0 >= -edge && x1 <= edge) {
            &[Side::Whole]
        } else {
            &[Side::In, Side::West, Side::East]
        };
        let plane = self.plane != Plane::Flat;
        let mut out = Vec::new();
        for &which in sides {
            for d in self.copies(b) {
                let mut pieces = Vec::new();
                for (i, points) in rings.iter().enumerate() {
                    let points = self.side(points, which);
                    let kept = if points.len() < 3 {
                        Vec::new()
                    } else if plane {
                        let before;
                        let points: &[P] = if self.antipode.is_some() {
                            before = self.before(&points);
                            &before
                        } else {
                            &points
                        };
                        self.thinned(&self.clipped(&self.flats(&self.densified(points, true)?)))
                    } else {
                        let inside = match b {
                            Some(b) => {
                                which == Side::Whole
                                    && b[0] + d >= self.fx0
                                    && b[2] + d <= self.fx1
                                    && b[1] >= self.fy0
                                    && b[3] <= self.fy1
                            }
                            None => false,
                        };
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
