//! Lines: the runs of a line within the frame, through the projection or a turn east or west,
//! drawn thinned on the page (map-clip's runs, line-runs and stroked; one-ring's on-plane, a
//! seam's side or an outline's piece), a route's way (draw-routes')

use std::borrow::Cow;

use crate::P;
use crate::cbor::Reader;
use crate::clip::moved;
use crate::map::{Map, Plane};

/// A group of lines `lines` draws: its kind (k), its lines (l)
pub(crate) struct Group<'a> {
    kind: &'a str,
    lines: Vec<Vec<P>>,
}

impl<'a> Group<'a> {
    pub(crate) fn read(r: &mut Reader<'a>) -> Result<Self, String> {
        let mut group = Self {
            kind: "",
            lines: Vec::new(),
        };
        r.dict("lines have no", |key, r| {
            match key {
                "k" => group.kind = r.text()?,
                "l" => group.lines = r.lines()?,
                _ => return Ok(false),
            }
            Ok(true)
        })?;
        Ok(group)
    }
}

/// A route's way `ways` draws: its points (p: a way, or on a plane a piece of it), its move a turn
/// east or west (d)
pub(crate) struct Way {
    pub(crate) points: Vec<P>,
    pub(crate) d: f64,
}

impl Way {
    pub(crate) fn read(r: &mut Reader) -> Result<Self, String> {
        let mut way = Self {
            points: Vec::new(),
            d: 0.0,
        };
        r.dict("a way has no", |key, r| {
            match key {
                "p" => way.points = r.points()?,
                "d" => way.d = r.num()?,
                _ => return Ok(false),
            }
            Ok(true)
        })?;
        Ok(way)
    }
}

impl Map {
    /// map-clip's runs: a line's runs of points within the frame (a little beyond), one point
    /// past each end; those of two points or more
    pub(crate) fn runs(&self, points: &[P]) -> Vec<Vec<P>> {
        let mut out = Vec::new();
        let mut run: Vec<P> = Vec::new();
        for (i, &q) in points.iter().enumerate() {
            let wide = q.0 >= self.fx0 && q.0 <= self.fx1 && q.1 >= self.fy0 && q.1 <= self.fy1;
            if wide {
                if run.is_empty() && i > 0 {
                    run.push(points[i - 1]);
                }
                run.push(q);
            } else if !run.is_empty() {
                run.push(q);
                out.push(std::mem::take(&mut run));
            }
        }
        if !run.is_empty() {
            out.push(run);
        }
        out.retain(|r| r.len() >= 2);
        out
    }

    /// map-clip's line-runs: lines as their runs within the frame: through the plane (each side
    /// cut every degree first, `densify`), or each seen a turn east or west too (spans)
    pub(crate) fn line_runs(&self, lines: &[Vec<P>], densify: bool) -> Result<Vec<Vec<P>>, String> {
        let mut out = Vec::new();
        if self.plane != Plane::Flat {
            for p in lines {
                self.plane_runs(p, densify, &mut out)?;
            }
        } else {
            for &d in &self.spans {
                for p in lines {
                    out.extend(self.runs(&moved(p, d)));
                }
            }
        }
        Ok(out)
    }

    /// A line's runs within the frame through the plane (each side cut every degree first,
    /// `densify`), after `out`'s
    fn plane_runs(&self, points: &[P], densify: bool, out: &mut Vec<Vec<P>>) -> Result<(), String> {
        let flats = if densify {
            self.flats(&self.densified(points, false)?)
        } else {
            self.flats(points)
        };
        out.extend(self.runs(&flats));
        Ok(())
    }

    /// one-ring's on-plane: a ring's points as lines on the page's plane, its copy moved by `d`
    /// (its sides cut to the frame)
    pub(crate) fn on_plane(&self, points: &[P], d: f64) -> Result<Vec<Vec<P>>, String> {
        if self.plane != Plane::Flat {
            let mut out = Vec::new();
            self.plane_runs(points, true, &mut out)?;
            Ok(out)
        } else {
            Ok(self.runs(&moved(points, d)))
        }
    }

    /// `lines`' group of lines on the page, as its kind draws them ("runs": their runs within the
    /// frame, through the plane or a turn east or west too; "cut": their runs within the frame
    /// as they are; "flat": each through the plane whole), of two points or more ("flat": all)
    pub(crate) fn drawn(&self, group: &Group) -> Result<Vec<Vec<P>>, String> {
        let lines = &group.lines;
        Ok(match group.kind {
            "runs" => self.stroked(self.line_runs(lines, false)?).collect(),
            "cut" => self.stroked(lines.iter().flat_map(|p| self.runs(p))).collect(),
            "flat" => lines.iter().map(|p| self.thinned(&self.flats(p))).collect(),
            other => return Err(format!("no lines of the kind {other}")),
        })
    }

    /// map-clip's stroked: runs drawn thinned on the page, those of two points or more
    pub(crate) fn stroked<R: AsRef<[P]>>(&self, runs: impl IntoIterator<Item = R>) -> impl Iterator<Item = Vec<P>> {
        runs.into_iter()
            .map(|r| self.thinned(r.as_ref()))
            .filter(|l| l.len() >= 2)
    }

    /// draw-routes' way: on a plane, a piece of it through the projection (each side cut every
    /// degree first), else the way moved by `d`; its number of points, and, when its box meets
    /// the frame (a little beyond), its points on the page, thinned, its last point's place
    /// after them when thinning left it out
    pub(crate) fn way(&self, points: &[P], d: f64) -> Result<(usize, Option<Vec<P>>), String> {
        let way = if self.plane != Plane::Flat {
            Cow::Owned(self.flats(&self.densified(points, false)?))
        } else {
            moved(points, d)
        };
        if way.is_empty() {
            return Ok((0, None));
        }
        let (mut x0, mut x1, mut y0, mut y1) = (way[0].0, way[0].0, way[0].1, way[0].1);
        for &(x, y) in &way[1..] {
            if x < x0 {
                x0 = x;
            }
            if x > x1 {
                x1 = x;
            }
            if y < y0 {
                y0 = y;
            }
            if y > y1 {
                y1 = y;
            }
        }
        if !(x1 >= self.fx0 && x0 <= self.fx1 && y1 >= self.fy0 && y0 <= self.fy1) {
            return Ok((way.len(), None));
        }
        let mut kept = self.thinned(&way);
        let last = self.on_page(*way.last().unwrap());
        if kept.last() != Some(&last) {
            kept.push(last);
        }
        Ok((way.len(), Some(kept)))
    }
}
