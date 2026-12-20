//! Rings as map-clip draws them, a layer's at once (its prepare and ring, once, one-ring's): each
//! ring's parts (wrapped round the 180th meridian on Equal Earth), each copy seen on the page,
//! its seams' sides and its sides but its seams as lines, written as they are worked out; and
//! rings' sizes, for the largest first (draw.typ's largest-first)

use std::collections::BTreeMap;

use crate::P;
use crate::answer::Answer;
use crate::calc::bounds_from;
use crate::cbor::{Reader, V};
use crate::clip::moved;
use crate::map::{Map, Plane};
use crate::seams::unseamed;

/// A ring of a layer: its points (p), its box or none (b), its group (g: whose rings' sides
/// along the 180th meridian are its own, `meridian_sides`; none: its own), the least it is drawn
/// from (l, raw: its box on the page as wide or as high; 0: always)
pub(crate) struct Item {
    pub(crate) points: Vec<P>,
    pub(crate) b: Option<[f64; 4]>,
    group: Option<String>,
    least: f64,
}

impl Item {
    /// A layer's rings, as `rings` is given them
    pub(crate) fn read_all(bytes: &[u8]) -> Result<Vec<Self>, String> {
        let mut r = Reader::new(bytes);
        let n = r.array()?;
        let mut items = Vec::with_capacity(r.room(n));
        for _ in 0..n {
            let mut item = Self {
                points: Vec::new(),
                b: None,
                group: None,
                least: 0.0,
            };
            r.dict("an item has no", |key, r| {
                match key {
                    "p" => item.points = r.points()?,
                    "b" => item.b = r.bounds()?,
                    "g" => {
                        if !r.null() {
                            item.group = Some(match r.value()? {
                                V::Text(t) => t,
                                V::Num(v) => v.to_string(),
                                _ => return Err("a group is a string or a number".into()),
                            });
                        }
                    }
                    "l" => item.least = r.num()?,
                    _ => return Ok(false),
                }
                Ok(true)
            })?;
            items.push(item);
        }
        Ok(items)
    }

    /// Its copy's points on the page (`kept`) drawn: three of them at least, its box as wide or
    /// as high as the least it is drawn from
    fn seen(&self, kept: &[P]) -> bool {
        if kept.len() < 3 {
            return false;
        }
        if self.least == 0.0 {
            return true;
        }
        // (f64's min and max, not `bounds`' calc.min and calc.max: they pass over a first point
        // NaN, which `bounds` keeps; a copy so, whose answer is refused, would be left out instead)
        let (mut x0, mut x1, mut y0, mut y1) = (kept[0].0, kept[0].0, kept[0].1, kept[0].1);
        for &(x, y) in &kept[1..] {
            x0 = x0.min(x);
            x1 = x1.max(x);
            y0 = y0.min(y);
            y1 = y1.max(y);
        }
        x1 - x0 >= self.least || y1 - y0 >= self.least
    }
}

impl Map {
    /// The layer's rings, each its parts (`wrapped`'s: the ring itself, but on Equal Earth across
    /// the 180th meridian), each `((drawn), (seams))`: drawn each copy seen (d, its points on the
    /// page, its seams' sides as lines, its sides but its seams as lines), seams each seam's
    /// index
    pub(crate) fn rings(&self, items: &[Item], out: &mut Answer) -> Result<(), String> {
        // (each group's sides, of all its rings)
        let mut groups: BTreeMap<&str, Vec<P>> = BTreeMap::new();
        for item in items {
            if let Some(g) = &item.group {
                self.meridian_sides(
                    std::iter::once(item.points.as_slice()),
                    groups.entry(g.as_str()).or_default(),
                );
            }
        }
        let mut own_sides = Vec::new();
        for item in items {
            let wrapped = self.wrapped(&item.points);
            let parts = wrapped.as_deref().unwrap_or(std::slice::from_ref(&item.points));
            out.open();
            for part in parts {
                let sides: &[P] = match &item.group {
                    Some(g) => &groups[g.as_str()],
                    None => {
                        own_sides.clear();
                        self.meridian_sides(std::iter::once(part.as_slice()), &mut own_sides);
                        &own_sides
                    }
                };
                let seams = self.seams(part, sides);
                // (its sides but the seams, as lines: one-ring's unseamed, once)
                let pieces = if seams.is_empty() {
                    Vec::new()
                } else {
                    unseamed(part, &seams)
                };
                out.text("((");
                for d in self.copies(item.b) {
                    let kept = if self.projection.plane != Plane::Flat {
                        self.thinned(
                            &self.clipped(
                                &self
                                    .projection
                                    .flats(&self.projection.densified(&self.before(part), true)?),
                            ),
                        )
                    } else {
                        self.thinned(&self.clipped(&moved(part, d)))
                    };
                    if item.seen(&kept) {
                        out.open();
                        out.number(d);
                        out.text(",");
                        out.line(&kept);
                        self.copy_sides(part, &seams, &pieces, d, out)?;
                        out.close();
                    }
                }
                out.text("), (");
                for &i in &seams {
                    out.count(i);
                }
                out.text(")),");
            }
            out.close();
        }
        Ok(())
    }

    /// A copy's sides as lines on the page (one-ring's, once): its seams' sides (each from its
    /// point to the next), then its sides but the seams (`pieces`)
    fn copy_sides(
        &self,
        part: &[P],
        seams: &[usize],
        pieces: &[Vec<P>],
        d: f64,
        out: &mut Answer,
    ) -> Result<(), String> {
        let n = part.len();
        out.open();
        for &i in seams {
            for line in self.stroked(self.on_plane(&[part[i], part[(i + 1) % n]], d)?) {
                out.line(&line);
            }
        }
        out.close();
        out.open();
        for piece in pieces {
            for line in self.stroked(self.on_plane(piece, d)?) {
                out.line(&line);
            }
        }
        out.close();
        Ok(())
    }
}

/// A ring's size, for the largest first (draw.typ's largest-first: a ring lying in another drawn
/// over it): its box's area read on some 24 of its points (every n / 24th, n its points: the
/// first, then each so many after), negated, the largest the least; none, 0
pub(crate) fn size(ring: &[P]) -> f64 {
    if ring.is_empty() {
        return 0.0;
    }
    let step = (ring.len() / 24).max(1);
    let (inf, ninf) = (f64::INFINITY, f64::NEG_INFINITY);
    let [x0, y0, x1, y1] = bounds_from([inf, inf, ninf, ninf], ring.iter().step_by(step).copied());
    -(x1 - x0) * (y1 - y0)
}
