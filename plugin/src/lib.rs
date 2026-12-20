//! notosaurus-atlas's geometry, as a Typst plugin: a layer's rings at once, each through the
//! map's projection (a long side cut every degree first), cut to the frame, put on the page and
//! thinned, as frame.typ's map-clip did in Typst; its seams found (meridian-sides, seam-side).
//!
//! Every number is worked out as Typst works it out: f64, the same operations in the same order,
//! Typst's own sin, cos and asin (the libm crate, at Typst's version), its powi, its round: the
//! page the same to the last digit. The answer is Typst code (lengths as Typst keeps them, raw,
//! written with every digit), read back with `eval`: the page's points never cast one by one in
//! Typst.

mod answer;
mod calc;
mod cbor;
mod clip;
mod map;
mod projection;
mod seams;

use std::collections::BTreeMap;
use std::fmt::Write;

use wasm_minimal_protocol::*;

use answer::{length, number};
use cbor::{Reader, V};
use clip::moved;
use map::{Map, Plane};

initiate_protocol!();

pub(crate) type P = (f64, f64);

/// A point in Typst's raw lengths (typst-library's AbsUnit::Pt raw_scale)
pub(crate) const PT: f64 = 127.0;

struct Item {
    points: Vec<P>,
    b: Option<[f64; 4]>,
    group: Option<String>,
    sides: Option<Vec<P>>,
    least: f64,
}

fn read_items(bytes: &[u8]) -> Result<Vec<Item>, String> {
    let mut r = Reader::new(bytes);
    let n = r.array()?;
    let mut items = Vec::with_capacity(n);
    for _ in 0..n {
        let mut item = Item {
            points: Vec::new(),
            b: None,
            group: None,
            sides: None,
            least: 0.0,
        };
        for _ in 0..r.map()? {
            match r.text()? {
                "p" => item.points = r.points()?,
                "b" => {
                    if !r.null() {
                        if r.array()? != 4 {
                            return Err("a box is (x0, y0, x1, y1)".into());
                        }
                        item.b = Some([r.num()?, r.num()?, r.num()?, r.num()?]);
                    }
                }
                "g" => {
                    if !r.null() {
                        item.group = Some(match r.value()? {
                            V::Text(t) => t,
                            V::Num(v) => v.to_string(),
                            _ => return Err("a group is a string or a number".into()),
                        });
                    }
                }
                "sd" => {
                    if !r.null() {
                        item.sides = Some(r.points()?);
                    }
                }
                "l" => item.least = r.num()?,
                other => return Err(format!("an item has no {other}")),
            }
        }
        items.push(item);
    }
    Ok(items)
}

/// Rings as `ring` draws them, a layer's at once: `config` the map (map-clip's), `items` the
/// rings (p: points, b: box or none, g: its group, whose rings' sides along the 180th meridian
/// are its own (meridian-sides), or sd: those sides, or neither: its own; l: the least it is
/// drawn from, raw). For each, its parts (wrapped's: the ring itself, but on Equal Earth
/// across the 180th meridian), each (drawn: ((d, points on the page), ...), seams: each seam's
/// index, its points when not the ring's own and it has seams, else none)
#[wasm_func]
pub fn rings(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let items = read_items(items)?;
    // (each group's sides, of all its rings)
    let mut groups: BTreeMap<&str, Vec<P>> = BTreeMap::new();
    for item in &items {
        if let Some(g) = &item.group {
            map.meridian_sides(
                std::iter::once(item.points.as_slice()),
                groups.entry(g.as_str()).or_default(),
            );
        }
    }
    let mut out = String::with_capacity(items.iter().map(|i| i.points.len()).sum::<usize>() * 24 + 16);
    out.push('(');
    for item in &items {
        let parts = map.wrapped(&item.points);
        let own = parts.is_none();
        let parts: Vec<&[P]> = match &parts {
            None => vec![item.points.as_slice()],
            Some(p) => p.iter().map(|p| p.as_slice()).collect(),
        };
        out.push('(');
        for part in parts {
            let mut own_sides = Vec::new();
            let sides: &[P] = if let Some(sd) = &item.sides {
                sd
            } else if let Some(g) = &item.group {
                &groups[g.as_str()]
            } else {
                map.meridian_sides(std::iter::once(part), &mut own_sides);
                &own_sides
            };
            let seams = map.seams(part, sides);
            out.push_str("((");
            for d in map.copies(item.b) {
                let kept = if map.plane != Plane::Flat {
                    map.thinned(&map.clipped(&map.flats(&map.densified(&map.before(part)))))
                } else {
                    map.thinned(&map.clipped(&moved(part, d)))
                };
                let seen = item.least == 0.0
                    || kept.len() >= 3 && {
                        let (mut x0, mut x1, mut y0, mut y1) = (kept[0].0, kept[0].0, kept[0].1, kept[0].1);
                        for &(x, y) in &kept[1..] {
                            x0 = x0.min(x);
                            x1 = x1.max(x);
                            y0 = y0.min(y);
                            y1 = y1.max(y);
                        }
                        x1 - x0 >= item.least || y1 - y0 >= item.least
                    };
                if kept.len() >= 3 && seen {
                    out.push('(');
                    number(&mut out, d);
                    out.push_str(", (");
                    for (x, y) in kept {
                        out.push('(');
                        length(&mut out, x);
                        out.push(',');
                        length(&mut out, y);
                        out.push_str("),");
                    }
                    out.push_str(")),");
                }
            }
            out.push_str("), (");
            for i in &seams {
                let _ = write!(out, "{i},");
            }
            out.push_str("), ");
            if own || seams.is_empty() {
                out.push_str("none");
            } else {
                out.push('(');
                for &(x, y) in part {
                    out.push('(');
                    number(&mut out, x);
                    out.push(',');
                    number(&mut out, y);
                    out.push_str("),");
                }
                out.push(')');
            }
            out.push_str("),");
        }
        out.push_str("),");
    }
    out.push(')');
    Ok(out.into_bytes())
}
