//! notosaurus-atlas's geometry, as a Typst plugin: the map's points through its projection and on
//! its page, a call a layer (a layer's rings, its lines, its shapes, its names' places): each
//! ring through the projection (a long side cut every degree first), cut to the frame, put on the
//! page and thinned, its seams found, as frame.typ's map-clip did in Typst; lines cut in runs
//! within the frame; points on the page, where a name goes; the names nearest one the atlas lacks.
//!
//! Every number is worked out as Typst works it out: f64, the same operations in the same order,
//! Typst's own sin, cos and asin (the libm crate, at Typst's version), its powi, its round: the
//! page the same to the last digit. The answer is Typst code (lengths as Typst keeps them, raw,
//! every digit) read with `eval`, CBOR (`project`'s floats, `arced`'s rings) or a byte a point
//! (`on_land`, `spots_on_land`): the page's points never cast one by one in Typst.

mod answer;
mod arcs;
mod calc;
mod cbor;
mod clip;
mod land;
mod lines;
mod map;
mod names;
mod page;
mod projection;
mod rings;
mod seams;
mod shapes;

#[cfg(test)]
mod exact;
#[cfg(test)]
mod malformed;
#[cfg(test)]
mod snapshots;
#[cfg(test)]
mod testing;

use wasm_minimal_protocol::*;

use answer::{Answer, NOT_FINITE, cbor_points};
use cbor::Reader;
use land::{Rings, Spots};
use lines::{Group, Way};
use map::{Clip, Map, Projection};
use page::{Paged, Place};
use rings::Item;
use shapes::Shape;

initiate_protocol!();

pub(crate) type P = (f64, f64);

/// A point in Typst's raw lengths (typst-library's AbsUnit::Pt raw_scale)
pub(crate) const PT: f64 = 127.0;

/// What a refusal says after what is wrong: never the map's author's (the package checks the
/// map's options and refuses them first, in its own words), what Typst sent the plugin
const BUG: &str =
    "(a bug of notosaurus-atlas: please report it at https://github.com/cchabanois/notosaurus-atlas/issues)";

/// A call's answer, worked out by `answer`; refused, the call named first, then what is wrong,
/// then `BUG`
fn called(call: &str, answer: impl FnOnce() -> Result<Vec<u8>, String>) -> Result<Vec<u8>, String> {
    answer().map_err(|e| format!("{call}: {e} {BUG}"))
}

/// Rings as map-clip's `rings` and `ring-parts` draw them, a layer's at once: `config` the clip's
/// (plugin.typ's clip-config: the projection, the page, the clip), `items` the rings (p: points,
/// b: box or none, g: its group, whose rings' sides along the 180th meridian are its own
/// (`meridian_sides`), or none: its own; l: the least it is drawn from, raw). For each, its parts (`wrapped`'s: the ring itself, but on Equal Earth across
/// the 180th meridian), each (drawn: each copy seen (d, its points on the page, its seams' sides as
/// lines, its sides but its seams as lines), seams: each seam's index)
#[wasm_func]
pub fn rings(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("rings", || {
        let (map, items) = (Map::<Clip>::read(config)?, Item::read_all(items)?);
        let mut out = Answer::new(items.iter().map(|i| i.points.len()).sum::<usize>() * 24 + 16);
        map.rings(&items, &mut out)?;
        out.end()
    })
}

/// Points through the projection (map-projection's `flats`): `config` the projection's
/// (plugin.typ's projection-config: its plane, its constants), `points` ((x, y), ...); the points
/// on its plane, as CBOR (floats)
#[wasm_func]
pub fn project(config: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    called("project", || {
        let flats = Projection::read(config)?.flats(&Reader::new(points).points()?);
        // (Typst's cbor reads NaN and infinities: refused here, as the other calls' answers are)
        if flats.iter().any(|&(x, y)| !x.is_finite() || !y.is_finite()) {
            return Err(NOT_FINITE.into());
        }
        Ok(cbor_points(&flats))
    })
}

/// Shapes' points on the page (map-page's `shape-pages`, map-projection's `plane-pages`: on a
/// plane each point through the projection, as map-page's `page` puts it): `config` the page's
/// (plugin.typ's page-config: the projection and the page), `items` each (p: its points,
/// densify: each side cut every degree first, "ring" a ring's (`densified`'s closed), "line" a
/// line's, none not)
#[wasm_func]
pub fn paged(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("paged", || {
        let (map, mut out) = (Map::<()>::read(config)?, Answer::new(items.len() * 2));
        Reader::new(items).each(|r| {
            out.line(&map.paged(Paged::read(r)?)?);
            Ok(())
        })?;
        out.end()
    })
}

/// Points of the atlas within the frame or not (map-projection's `insides`): `config` the page's;
/// `(true, false, ...)`
#[wasm_func]
pub fn inside(config: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    called("inside", || {
        let (map, mut out) = (Map::<()>::read(config)?, Answer::new(points.len() / 2));
        for i in map.inside(&Reader::new(points).points()?) {
            out.text(if i { "true," } else { "false," });
        }
        out.end()
    })
}

/// Where names go (map-page's `places-of` and `river-places`): `config` the clip's,
/// `items` each (at: a region's, relief's or water's places) or (l: a river's lines); each its
/// point, or none
#[wasm_func]
pub fn places(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("places", || {
        let (map, mut out) = (Map::<Clip>::read(config)?, Answer::new(64));
        Reader::new(items).each(|r| {
            match map.place(&Place::read(r)?) {
                Some(q) => out.spot(q),
                None => out.text("none"),
            }
            out.text(",");
            Ok(())
        })?;
        out.end()
    })
}

/// Lines drawn on the page, thinned: `config` the clip's, `groups` each (kind: "runs"
/// their runs within the frame, through the plane or a turn east or west too (`line_runs`), "cut"
/// their runs within the frame as they are, "flat" each through the plane whole; l: its lines);
/// each group's lines on the page, of two points or more ("flat": all of them)
#[wasm_func]
pub fn lines(config: &[u8], groups: &[u8]) -> Result<Vec<u8>, String> {
    called("lines", || {
        let (map, mut out) = (Map::<Clip>::read(config)?, Answer::new(groups.len() * 2));
        Reader::new(groups).each(|r| {
            out.lines(map.drawn(&Group::read(r)?)?);
            Ok(())
        })?;
        out.end()
    })
}

/// Routes' ways (map-clip's `ways-of`, draw-routes'): `config` the clip's, `items` each
/// (p: a way, or on a plane a piece of it, shift: its move a turn east or west); each (its number of
/// points on the plane, its points on the page, thinned, its end's place last; none when it misses
/// the frame)
#[wasm_func]
pub fn ways(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("ways", || {
        let (map, mut out) = (Map::<Clip>::read(config)?, Answer::new(items.len() * 2));
        Reader::new(items).each(|r| {
            let way = Way::read(r)?;
            let (n, kept) = map.way(&way.points, way.shift)?;
            out.open();
            out.count(n);
            match kept {
                Some(kept) => out.line(&kept),
                None => out.text("none,"),
            }
            out.close();
            Ok(())
        })?;
        out.end()
    })
}

/// Polygons with their holes on the page (map-clip's `shape-paths`): `config` the clip's,
/// `items` each (b: its box or none, r: its rings, the outer one first, of points or stored by
/// delta); each its copies seen, each its rings on the page
#[wasm_func]
pub fn shapes(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("shapes", || {
        let (map, mut out) = (Map::<Clip>::read(config)?, Answer::new(items.len() * 2));
        Reader::new(items).each(|r| {
            let shape = Shape::read(r)?;
            out.open();
            for copy in map.shape_paths(&shape.rings, shape.b)? {
                out.lines(&copy);
            }
            out.close();
            Ok(())
        })?;
        out.end()
    })
}

/// Points within rings (geometry.typ's `within-rings`; the atlas's or the page's, as given):
/// `rings` the rings, `points` the points; for each point a byte, 1 when it is within one of the
/// rings (even-odd), else 0
#[wasm_func]
pub fn on_land(rings: &[u8], points: &[u8]) -> Result<Vec<u8>, String> {
    called("on_land", || {
        let rings = Rings::new(Reader::new(rings).lines()?);
        let points = Reader::new(points).points()?;
        Ok(points.into_iter().map(|q| rings.any(q) as u8).collect())
    })
}

/// A name's spots on its country's land (map-page's `spots-on-land`, place-names'): `config` the
/// clip's, `rings` the land's rings, `spots` (w: the name's width, h: its height, at:
/// each spot's top left; raw lengths); for each spot a byte, 1 when its corners and its sides'
/// middles are all on the land, else 0
#[wasm_func]
pub fn spots_on_land(config: &[u8], rings: &[u8], spots: &[u8]) -> Result<Vec<u8>, String> {
    called("spots_on_land", || {
        let (map, rings) = (Map::<Clip>::read(config)?, Rings::new(Reader::new(rings).lines()?));
        let Spots { w, h, at } = Spots::read(spots)?;
        Ok(map.on_land(&rings, w, h, &at).into_iter().map(|b| b as u8).collect())
    })
}

/// The places nearest a name the atlas lacks (names.typ's nearest-names): `key` the name as
/// folded (UTF-8), `places` each place's keys, folded; each place near it, in their order, as
/// Typst code: (its index, its least distance, its keys' indices at that distance)
#[wasm_func]
pub fn nearest(key: &[u8], places: &[u8]) -> Result<Vec<u8>, String> {
    called("nearest", || {
        let key = std::str::from_utf8(key).map_err(|e| format!("the name is not UTF-8 ({e})"))?;
        let (places, mut out) = (names::read_places(&mut Reader::new(places))?, Answer::new(64));
        for (i, d, at) in names::nearest(key, &places) {
            out.open();
            out.count(i);
            out.whole(d);
            out.open();
            for j in at {
                out.count(j);
            }
            out.text(")),");
        }
        out.end()
    })
}

/// Rings' sizes, for the largest first (draw.typ's largest-first: a ring lying in another drawn
/// over it): `rings` the rings, of points or stored by delta; for each, its box's area read on
/// some 24 of its points (every n / 24th, n its points: the first, then each so many after),
/// negated, the largest the least
#[wasm_func]
pub fn sizes(rings: &[u8]) -> Result<Vec<u8>, String> {
    called("sizes", || {
        let (rings, mut out) = (Reader::new(rings).lines()?, Answer::new(64));
        for ring in &rings {
            out.number(rings::size(ring));
            out.text(",");
        }
        out.end()
    })
}

/// Places whose rings are stored in arcs (data.typ's arced): `arcs` their file's arcs (each its
/// points by delta from the one before, the arcs one after the other), `items` each place's
/// rings, each its arcs (~i: arc i backwards); each place's rings, each by delta (x, y, dx, dy,
/// ...: as the atlas's files store a ring), as CBOR
#[wasm_func]
pub fn arced(arcs: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    called("arced", || arcs::arced(arcs, items))
}

/// A data file of the atlas's as it is stored, zlib-compressed (RFC 1950: deflate, its Adler-32
/// checked), read back: its bytes as they were (the CBOR that `cbor` reads)
#[wasm_func]
pub fn inflate(data: &[u8]) -> Result<Vec<u8>, String> {
    called("inflate", || {
        miniz_oxide::inflate::decompress_to_vec_zlib(data).map_err(|e| format!("not zlib data: {e}"))
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::map::Plane;
    use crate::testing::{C, cbor_points, config_of, deg, projection};

    /// `inflate`'s answer: the bytes compressed, as they were; bytes not compressed refused
    #[test]
    fn inflate_back() {
        let data: Vec<u8> = (0..5000u32).flat_map(|i| (i % 251).to_le_bytes()).collect();
        let packed = miniz_oxide::deflate::compress_to_vec_zlib(&data, 9);
        assert!(packed.len() < data.len() / 4);
        assert_eq!(inflate(&packed).unwrap(), data);
        assert!(inflate(&data).err().unwrap().starts_with("inflate: not zlib data"));
    }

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
        let config = config_of(&p, 1, vec![]);
        let points = deg(&[(10.0, 45.0), (-30.5, 60.25)]);
        let answer = project(&config, &cbor_points(&points).bytes()).unwrap();
        assert_eq!(answer, answer::cbor_points(&p.flats(&points)));
        // (a config without one of its constants: refused, its key named)
        let refused = project(&config_of(&p, 1, vec![("projection.mm", C::Raw(vec![]))]), &answer);
        assert_eq!(
            refused.err().unwrap(),
            format!("project: config: projection: no mm {BUG}")
        );
    }
}
