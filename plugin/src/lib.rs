//! notosaurus-atlas's geometry, as a Typst plugin: the map's points through its projection and on
//! its page, a call a layer (a layer's rings, its lines, its shapes, its names' places): each
//! ring through the projection (a long side cut every degree first), cut to the frame, put on the
//! page and thinned, its seams found, as frame.typ's map-clip did in Typst; lines cut in runs
//! within the frame; points on the page, where a name goes; the names nearest one the atlas lacks.
//!
//! Every number is worked out as Typst works it out: f64, the same operations in the same order,
//! Typst's own sin, cos and asin (the libm crate, at Typst's version), its powi, its round: the
//! page the same to the last digit. The answer is Typst code (lengths as Typst keeps them, raw,
//! written with every digit), read back with `eval`, or CBOR (`project`'s floats): the page's
//! points never cast one by one in Typst.

mod answer;
mod arcs;
mod calc;
mod cbor;
mod clip;
mod land;
mod lines;
#[cfg(test)]
mod malformed;
mod map;
mod names;
mod page;
mod projection;
mod seams;
mod shapes;

use std::collections::BTreeMap;
use std::fmt::Write;

use wasm_minimal_protocol::*;

use answer::{NOT_FINITE, cbor_points, finite, line, lines as write_lines, number, spot};
use cbor::{Reader, V};
use clip::moved;
use land::Rings;
use map::{Map, Plane};
use seams::unseamed;

initiate_protocol!();

pub(crate) type P = (f64, f64);

/// A point in Typst's raw lengths (typst-library's AbsUnit::Pt raw_scale)
pub(crate) const PT: f64 = 127.0;

/// What a refusal says after what is wrong: never the map's author's (the package checks the
/// map's options and refuses them first, in its own words), what Typst sent the plugin
const BUG: &str =
    "(a bug of notosaurus-atlas: please report it at https://github.com/cchabanois/notosaurus-atlas/issues)";

/// A call's answer; refused, the call named first, then what is wrong, then `BUG`
fn called(call: &str, answer: Result<Vec<u8>, String>) -> Result<Vec<u8>, String> {
    answer.map_err(|e| format!("{call}: {e} {BUG}"))
}

struct Item {
    points: Vec<P>,
    b: Option<[f64; 4]>,
    group: Option<String>,
    least: f64,
}

fn read_items(bytes: &[u8]) -> Result<Vec<Item>, String> {
    let mut r = Reader::new(bytes);
    let n = r.array()?;
    let mut items = Vec::with_capacity(r.room(n));
    for _ in 0..n {
        let mut item = Item {
            points: Vec::new(),
            b: None,
            group: None,
            least: 0.0,
        };
        for _ in 0..r.map()? {
            match r.text()? {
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
                other => return Err(format!("an item has no {other}")),
            }
        }
        items.push(item);
    }
    Ok(items)
}

/// Rings as `ring` draws them, a layer's at once: `config` the map (map-clip's), `items` the
/// rings (p: points, b: box or none, g: its group, whose rings' sides along the 180th meridian
/// are its own (meridian-sides), or none: its own; l: the least it is drawn from, raw). For each,
/// its parts (wrapped's: the ring itself, but on Equal Earth across the 180th meridian), each
/// (drawn: each copy seen (d, its points on the page, its seams' sides as lines, its sides but
/// its seams as lines), seams: each seam's index)
#[wasm_func]
pub fn rings(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("rings", rings_of(config, items))
}

fn rings_of(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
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
        let parts: Vec<&[P]> = match &parts {
            None => vec![item.points.as_slice()],
            Some(p) => p.iter().map(|p| p.as_slice()).collect(),
        };
        out.push('(');
        for part in parts {
            let mut own_sides = Vec::new();
            let sides: &[P] = if let Some(g) = &item.group {
                &groups[g.as_str()]
            } else {
                map.meridian_sides(std::iter::once(part), &mut own_sides);
                &own_sides
            };
            let seams = map.seams(part, sides);
            // (its seams' sides and its sides but the seams, as lines: one-ring's)
            let n = part.len();
            let seam_sides: Vec<Vec<P>> = seams.iter().map(|&i| vec![part[i], part[(i + 1) % n]]).collect();
            let pieces = if seams.is_empty() {
                Vec::new()
            } else {
                unseamed(part, &seams)
            };
            out.push_str("((");
            for d in map.copies(item.b) {
                let kept = if map.plane != Plane::Flat {
                    map.thinned(&map.clipped(&map.flats(&map.densified(&map.before(part), true)?)))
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
                    out.push(',');
                    line(&mut out, &kept);
                    let mut cover: Vec<Vec<P>> = Vec::new();
                    for side in &seam_sides {
                        cover.extend(map.stroked(&map.on_plane(side, d)?));
                    }
                    write_lines(&mut out, &cover);
                    let mut drawn: Vec<Vec<P>> = Vec::new();
                    for piece in &pieces {
                        drawn.extend(map.stroked(&map.on_plane(piece, d)?));
                    }
                    write_lines(&mut out, &drawn);
                    out.push_str("),");
                }
            }
            out.push_str("), (");
            for i in &seams {
                let _ = write!(out, "{i},");
            }
            out.push_str(")),");
        }
        out.push_str("),");
    }
    out.push(')');
    finite(out)
}

/// Points through the projection (plane-of's flats): `config` the projection (its plane, its
/// constants), `points` ((x, y), ...); the points on its plane, as CBOR (floats)
#[wasm_func]
pub fn project(config: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    called("project", project_of(config, points))
}

fn project_of(config: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let points = Reader::new(points).points()?;
    let flats = map.flats(&points);
    // (Typst's cbor reads NaN and infinities: refused here, as the other calls' answers are)
    if flats.iter().any(|&(x, y)| !x.is_finite() || !y.is_finite()) {
        return Err(NOT_FINITE.into());
    }
    Ok(cbor_points(&flats))
}

/// Shapes' points on the page, shape-page's (on a plane each point through the projection, as
/// `page` puts it): `config` the projection and the page (map-projection's), `items` each (p: its
/// points, d: each side cut every degree first, 1 a ring's (densified's closed), 2 a line's, 0 not)
#[wasm_func]
pub fn paged(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("paged", paged_of(config, items))
}

fn paged_of(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let mut r = Reader::new(items);
    let mut out = String::from("(");
    for _ in 0..r.array()? {
        let (mut points, mut dense) = (Vec::new(), 0.0);
        for _ in 0..r.map()? {
            match r.text()? {
                "p" => points = r.points()?,
                "d" => dense = r.num()?,
                other => return Err(format!("a shape has no {other}")),
            }
        }
        if dense != 0.0 {
            points = map.densified(&points, dense == 1.0)?;
        }
        line(&mut out, &map.shape_page(&points)?);
    }
    out.push(')');
    finite(out)
}

/// Points of the atlas within the frame or not (map-projection's inside): `config` the projection
/// and the page; `(true, false, ...)`
#[wasm_func]
pub fn inside(config: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    called("inside", inside_of(config, points))
}

fn inside_of(config: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let points = Reader::new(points).points()?;
    let mut out = String::from("(");
    for i in map.inside(&points) {
        out.push_str(if i { "true," } else { "false," });
    }
    out.push(')');
    Ok(out.into_bytes())
}

/// Where names go (map-page's place-of and river-place): `config` the map (map-clip's), `items`
/// each (at: a region's, relief's or water's places) or (l: a river's lines); each its point, or
/// none
#[wasm_func]
pub fn places(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("places", places_of(config, items))
}

fn places_of(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let mut r = Reader::new(items);
    let mut out = String::from("(");
    for _ in 0..r.array()? {
        if r.map()? != 1 {
            return Err("a place is (at: ...) or (l: ...)".into());
        }
        let found = match r.text()? {
            "at" => map.place_of(&r.points()?),
            "l" => map.river_place(&r.lines()?),
            other => return Err(format!("a place has no {other}")),
        };
        match found {
            Some(q) => spot(&mut out, q),
            None => out.push_str("none"),
        }
        out.push(',');
    }
    out.push(')');
    finite(out)
}

/// Lines drawn on the page, thinned: `config` the map (map-clip's), `groups` each (k: "runs"
/// their runs within the frame, through the plane or a turn east or west too (line-runs'), "cut"
/// their runs within the frame as they are, "flat" each through the plane whole; l: its lines);
/// each group's lines on the page, of two points or more ("flat": all of them)
#[wasm_func]
pub fn lines(config: &[u8], groups: &[u8]) -> Result<Vec<u8>, String> {
    called("lines", lines_of(config, groups))
}

fn lines_of(config: &[u8], groups: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let mut r = Reader::new(groups);
    let mut out = String::from("(");
    for _ in 0..r.array()? {
        let (mut lines, mut kind) = (Vec::new(), String::new());
        for _ in 0..r.map()? {
            match r.text()? {
                "k" => kind = r.text()?.to_string(),
                "l" => lines = r.lines()?,
                other => return Err(format!("lines have no {other}")),
            }
        }
        let drawn = match kind.as_str() {
            "runs" => map.stroked(&map.line_runs(&lines, false)?),
            "cut" => map.stroked(&lines.iter().flat_map(|p| map.runs(p)).collect::<Vec<_>>()),
            "flat" => lines.iter().map(|p| map.thinned(&map.flats(p))).collect(),
            other => return Err(format!("no lines of the kind {other}")),
        };
        write_lines(&mut out, &drawn);
    }
    out.push(')');
    finite(out)
}

/// Routes' ways (draw-routes'): `config` the map (map-clip's), `items` each (p: a way, or on a
/// plane a piece of it, d: its move a turn east or west); each (its number of points on the
/// plane, its points on the page, thinned, its end's place last; none when it misses the frame)
#[wasm_func]
pub fn ways(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("ways", ways_of(config, items))
}

fn ways_of(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let mut r = Reader::new(items);
    let mut out = String::from("(");
    for _ in 0..r.array()? {
        let (mut points, mut d) = (Vec::new(), 0.0);
        for _ in 0..r.map()? {
            match r.text()? {
                "p" => points = r.points()?,
                "d" => d = r.num()?,
                other => return Err(format!("a way has no {other}")),
            }
        }
        let (n, kept) = map.way(&points, d)?;
        let _ = write!(out, "({n},");
        match kept {
            Some(kept) => line(&mut out, &kept),
            None => out.push_str("none,"),
        }
        out.push_str("),");
    }
    out.push(')');
    finite(out)
}

/// Polygons with their holes on the page (map-clip's shape-paths): `config` the map (map-clip's),
/// `items` each (b: its box or none, r: its rings, the outer one first, of points or stored by
/// delta); each its copies seen, each its rings on the page
#[wasm_func]
pub fn shapes(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("shapes", shapes_of(config, items))
}

fn shapes_of(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let mut r = Reader::new(items);
    let mut out = String::from("(");
    for _ in 0..r.array()? {
        let (mut rings, mut b) = (Vec::new(), None);
        for _ in 0..r.map()? {
            match r.text()? {
                "b" => b = r.bounds()?,
                "r" => rings = r.lines()?,
                other => return Err(format!("a shape has no {other}")),
            }
        }
        out.push('(');
        for copy in map.shape_paths(&rings, b)? {
            write_lines(&mut out, &copy);
        }
        out.push_str("),");
    }
    out.push(')');
    finite(out)
}

/// Points within rings (geometry.typ's on-land, once; the atlas's or the page's, as given):
/// `rings` the rings, `points` the points; for each point a byte, 1 when it is within one of the
/// rings (even-odd), else 0
#[wasm_func]
pub fn on_land(rings: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    called("on_land", on_land_of(rings, points))
}

fn on_land_of(rings: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    let rings = Rings::new(Reader::new(rings).lines()?);
    let points = Reader::new(points).points()?;
    Ok(points.into_iter().map(|q| rings.any(q) as u8).collect())
}

/// A name's spots on its country's land (place-names' search): `config` the map (map-clip's),
/// `rings` the land's rings, `spots` (w: the name's width, h: its height, at: each spot's top
/// left; raw lengths); for each spot a byte, 1 when its corners and its sides' middles are all on
/// the land, else 0
#[wasm_func]
pub fn spots_on_land(config: &[u8], rings: &[u8], spots: &[u8]) -> Result<Vec<u8>, String> {
    called("spots_on_land", spots_on_land_of(config, rings, spots))
}

fn spots_on_land_of(config: &[u8], rings: &[u8], spots: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let rings = Rings::new(Reader::new(rings).lines()?);
    let mut r = Reader::new(spots);
    let (mut w, mut h, mut at) = (0.0, 0.0, Vec::new());
    for _ in 0..r.map()? {
        match r.text()? {
            "w" => w = r.num()?,
            "h" => h = r.num()?,
            "at" => at = r.points()?,
            other => return Err(format!("spots have no {other}")),
        }
    }
    Ok(map.on_land(&rings, w, h, &at).into_iter().map(|b| b as u8).collect())
}

/// The places nearest a name the atlas lacks (names.typ's nearest-names): `key` the name as
/// folded (UTF-8), `places` each place's keys, folded; each place near it, in their order, as
/// Typst code: (its index, its least distance, its keys' indices at that distance)
#[wasm_func]
pub fn nearest(key: &[u8], places: &[u8]) -> Result<Vec<u8>, String> {
    called("nearest", nearest_of(key, places))
}

fn nearest_of(key: &[u8], places: &[u8]) -> Result<Vec<u8>, String> {
    let key = std::str::from_utf8(key).map_err(|e| format!("the name is not UTF-8 ({e})"))?;
    let mut r = Reader::new(places);
    let n = r.array()?;
    let mut all = Vec::with_capacity(r.room(n));
    for _ in 0..n {
        let m = r.array()?;
        let mut keys = Vec::with_capacity(r.room(m));
        for _ in 0..m {
            keys.push(r.text()?);
        }
        all.push(keys);
    }
    let mut out = String::from("(");
    for (i, d, at) in names::nearest(key, &all) {
        let _ = write!(out, "({i},{d},(");
        for j in at {
            let _ = write!(out, "{j},");
        }
        out.push_str(")),");
    }
    out.push(')');
    Ok(out.into_bytes())
}

/// Rings' sizes, for the largest first (draw.typ's largest-first: a ring lying in another drawn
/// over it): `rings` the rings, of points or stored by delta; for each, its box's area read on
/// some 24 of its points (every n / 24th, n its points: the first, then each so many after),
/// negated, the largest the least
#[wasm_func]
pub fn sizes(rings: &[u8]) -> Result<Vec<u8>, String> {
    called("sizes", sizes_of(rings))
}

fn sizes_of(rings: &[u8]) -> Result<Vec<u8>, String> {
    let rings = Reader::new(rings).lines()?;
    let mut out = String::from("(");
    for ring in &rings {
        let step = (ring.len() / 24).max(1);
        let (mut x0, mut x1, mut y0, mut y1) = (f64::INFINITY, f64::NEG_INFINITY, f64::INFINITY, f64::NEG_INFINITY);
        for &(x, y) in ring.iter().step_by(step) {
            x0 = x0.min(x);
            x1 = x1.max(x);
            y0 = y0.min(y);
            y1 = y1.max(y);
        }
        number(&mut out, if ring.is_empty() { 0.0 } else { -(x1 - x0) * (y1 - y0) });
        out.push(',');
    }
    out.push(')');
    finite(out)
}

/// Places whose rings are stored in arcs (data.typ's arced): `arcs` their file's arcs (each its
/// points by delta from the one before, the arcs one after the other), `items` each place's
/// rings, each its arcs (~i: arc i backwards); each place's rings, each by delta (x, y, dx, dy,
/// ...: as the atlas's files store a ring), as CBOR
#[wasm_func]
pub fn arced(arcs: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("arced", arcs::arced(arcs, items))
}

#[cfg(test)]
mod exact;
#[cfg(test)]
mod snapshots;
#[cfg(test)]
mod testing;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testing::{C, cbor_points, deg, projection};

    /// The pattern of a test through a call as Typst makes it: its arguments as CBOR, its answer
    /// as Typst code
    #[test]
    fn sizes_through_cbor() {
        let rings = C::A(vec![
            cbor_points(&[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]),
            // (by delta: (1, 1), (3, 1), (3, 2))
            C::A(vec![C::I(1), C::I(1), C::I(2), C::I(0), C::I(0), C::I(1)]),
            C::A(vec![]),
        ]);
        let answer = sizes(&rings.bytes()).unwrap();
        assert_eq!(String::from_utf8(answer).unwrap(), "(-12,-2,0,)");
    }

    #[test]
    fn on_land_through_cbor() {
        let rings = C::A(vec![cbor_points(&[(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)])]);
        let points = cbor_points(&[(5.0, 5.0), (15.0, 5.0), (5.0, 10.0), (0.0, 5.0)]);
        assert_eq!(on_land(&rings.bytes(), &points.bytes()).unwrap(), vec![1, 0, 0, 1]);
    }

    /// `project`'s answer: the projection's flats, each float's bits as they are
    #[test]
    fn project_through_cbor() {
        let p = projection(Plane::Lambert, 1.0, 30.0, 60.0, 45.0, 10.0);
        let config = C::M(vec![
            ("plane", C::B(true)),
            ("projection", C::T("lambert")),
            ("sign", C::F(1.0)),
            ("s", C::F(p.s)),
            (
                "consts",
                C::M(vec![
                    ("rad", C::F(p.rad)),
                    ("deg", C::F(p.deg)),
                    ("big", C::F(p.big)),
                    ("n", C::F(p.n)),
                    ("c", C::F(p.c)),
                    ("r0", C::F(p.r0)),
                    ("middle", C::F(p.middle)),
                    ("lon0", C::F(p.lon0)),
                    ("sin1", C::F(p.sin1)),
                    ("cos1", C::F(p.cos1)),
                    ("a1", C::F(p.a[0])),
                    ("a2", C::F(p.a[1])),
                    ("a3", C::F(p.a[2])),
                    ("a4", C::F(p.a[3])),
                    ("mm", C::F(p.mm)),
                ]),
            ),
        ]);
        let points = deg(&[(10.0, 45.0), (-30.5, 60.25)]);
        let answer = project(&config.bytes(), &cbor_points(&points).bytes()).unwrap();
        assert_eq!(answer, answer::cbor_points(&p.flats(&points)));
        // (a config without its constants: refused, its key named)
        let refused = project(&C::M(vec![("plane", C::B(true))]).bytes(), &answer);
        assert_eq!(refused.err().unwrap(), format!("project: config: no consts {BUG}"));
    }
}
