//! Shapes: a polygon with its holes (its rings, the outer one first: an elevation class's, a
//! veil with an enclave left out) as a path's pieces on the page, each ring as `ring` draws it
//! (map-clip's shape-paths)

use crate::P;
use crate::clip::{cut, moved};
use crate::map::{Map, Plane};

/// A ring as shape-paths is given it: its points, or stored by delta (`packed`, the atlas's
/// files': x, y, dx, dy, ...)
pub(crate) enum Ring {
    Points(Vec<P>),
    Packed(Vec<f64>),
}

#[derive(Clone, Copy, PartialEq)]
enum Side {
    Whole,
    In,
    West,
    East,
}

impl Map {
    /// shape-paths' gridded and unpacked: a ring thinned on the atlas's grid by a cell of the page
    /// (as `before`, on any projection: a fill's edge needs no finer), read back first when packed
    fn gridded(&self, ring: &Ring) -> Vec<P> {
        let fill_cell = 2.0 * self.before_cell;
        let mut kept = Vec::new();
        let mut cell: Option<(f64, f64)> = None;
        let mut keep = |x: f64, y: f64| {
            let here = ((x / fill_cell).floor(), (y / fill_cell).floor());
            if cell != Some(here) {
                kept.push((x, y));
                cell = Some(here);
            }
        };
        match ring {
            Ring::Points(points) => {
                for &(x, y) in points {
                    keep(x, y);
                }
            }
            Ring::Packed(flat) => {
                let (mut x, mut y) = (0.0, 0.0);
                for p in flat.chunks(2) {
                    x += p[0];
                    y += p[1];
                    keep(x, y);
                }
            }
        }
        kept
    }

    /// map-clip's shape-paths: a polygon's rings on the page, for one path filled even-odd, each
    /// copy of it seen (a turn east or west; on Equal Earth, its parts either side of the 180th
    /// meridian) its own rings, none when nothing of it is; `b` its box or none. Its points first
    /// thinned on the atlas's grid, then cut to the frame only when it crosses it
    pub(crate) fn shape_paths(&self, rings: &[Ring], b: Option<[f64; 4]>) -> Vec<Vec<Vec<P>>> {
        let rings: Vec<Vec<P>> = rings.iter().map(|r| self.gridded(r)).collect();
        let (x0, x1) = match b {
            Some(b) => (b[0], b[2]),
            None => {
                let first = &rings[0];
                let (mut lo, mut hi) = (first[0].0, first[0].0);
                for &(x, _) in &first[1..] {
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
        let side = |points: &[P], which: Side| -> Vec<P> {
            match which {
                Side::Whole => points.to_vec(),
                Side::In => {
                    let inner = cut(points, 0, -edge, true);
                    if !inner.is_empty() {
                        cut(&inner, 0, edge, false)
                    } else {
                        inner
                    }
                }
                Side::West => moved(&cut(points, 0, edge, true), -2.0 * edge),
                Side::East => moved(&cut(points, 0, -edge, false), 2.0 * edge),
            }
        };
        let plane = self.plane != Plane::Flat;
        let mut out = Vec::new();
        for &which in sides {
            for d in self.copies(b) {
                let mut pieces = Vec::new();
                for (i, points) in rings.iter().enumerate() {
                    let points = side(points, which);
                    let kept = if points.len() < 3 {
                        Vec::new()
                    } else if plane {
                        let points = if self.antipode.is_some() {
                            self.before(&points)
                        } else {
                            points
                        };
                        self.thinned(&self.clipped(&self.flats(&self.densified(&points, true))))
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
                        self.thinned(&if inside { moved } else { self.clipped(&moved) })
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
        out
    }
}
