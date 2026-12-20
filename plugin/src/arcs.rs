//! Rings stored in arcs (tools/atlas_archives.py's arced, TopoJSON's way: a border two rings
//! share, one arc, stored once: a country's regions, its fine outlines, a past period's states),
//! read back as data.typ's arced did in Typst, each ring then stored by delta as the atlas's other
//! rings are: the plugin reads it so itself, Typst only where it needs the points (points-of)

use crate::answer::{cbor_array, cbor_int};
use crate::cbor::Reader;

/// Places' rings from their arcs: `arcs` the file's (each its points by delta from the one before,
/// the arcs one after the other), `items` each place's rings, each its arcs (~i: arc i
/// backwards); only the arcs up to the last one the items name read. A ring: its arcs' points one
/// after the other, each arc's first (the one before's last) once, its last (its first again)
/// left out; written by delta (x, y, dx, dy, ...), each place its rings, as CBOR
pub(crate) fn arced(arcs: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    let mut r = Reader::new(items);
    let n = r.array()?;
    let mut places: Vec<Vec<Vec<i64>>> = Vec::with_capacity(r.room(n));
    for _ in 0..n {
        let n = r.array()?;
        let mut rings = Vec::with_capacity(r.room(n));
        for _ in 0..n {
            let m = r.array()?;
            rings.push((0..m).map(|_| r.int()).collect::<Result<Vec<_>, _>>()?);
        }
        places.push(rings);
    }
    let needed = places
        .iter()
        .flatten()
        .flatten()
        .map(|&i| if i >= 0 { i + 1 } else { -i })
        .max()
        .unwrap_or(0) as usize;
    // (the arcs' points one after the other, each arc from its start: `starts`, and the end)
    let mut r = Reader::new(arcs);
    if r.array()? < needed {
        return Err(format!("no arc {needed}"));
    }
    let mut xs: Vec<i64> = Vec::new();
    let mut ys: Vec<i64> = Vec::new();
    let mut starts = Vec::with_capacity(r.room(needed) + 1);
    let (mut x, mut y) = (0, 0);
    for _ in 0..needed {
        starts.push(xs.len());
        let n = r.array()?;
        if n % 2 != 0 {
            return Err("arced: an arc by delta is (dx, dy, ...): an even length".into());
        }
        for _ in 0..n / 2 {
            x += r.int()?;
            y += r.int()?;
            xs.push(x);
            ys.push(y);
        }
    }
    starts.push(xs.len());
    let mut out = Vec::with_capacity(arcs.len() * 2);
    cbor_array(&mut out, places.len());
    for rings in &places {
        cbor_array(&mut out, rings.len());
        for refs in rings {
            // (its points: each arc's but the first's first, the ring's last left out)
            let along: usize = refs.iter().map(|&i| arc_len(&starts, i)).sum();
            let n = (along + 1).saturating_sub(refs.len()).saturating_sub(1);
            cbor_array(&mut out, 2 * n);
            let (mut x0, mut y0, mut left) = (0, 0, n);
            for (j, &i) in refs.iter().enumerate() {
                let (a, b) = (starts[arc(i)], starts[arc(i) + 1]);
                let from = if j == 0 { 0 } else { 1 };
                for k in from..b - a {
                    if left == 0 {
                        break;
                    }
                    let at = if i >= 0 { a + k } else { b - 1 - k };
                    cbor_int(&mut out, xs[at] - x0);
                    cbor_int(&mut out, ys[at] - y0);
                    (x0, y0, left) = (xs[at], ys[at], left - 1);
                }
            }
        }
    }
    Ok(out)
}

/// An arc's index (~i: arc i backwards)
fn arc(i: i64) -> usize {
    if i >= 0 { i as usize } else { (-1 - i) as usize }
}

/// An arc's number of points
fn arc_len(starts: &[usize], i: i64) -> usize {
    starts[arc(i) + 1] - starts[arc(i)]
}
