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
    // (the arcs read: up to the last one the items name; an index beyond them refused, by its
    // own number, never negated: ~i64::MIN, arc i64::MAX)
    let last = places.iter().flatten().flatten().map(|&i| arc(i)).max();
    // (the arcs' points one after the other, each arc from its start: `starts`, and the end)
    let mut r = Reader::new(arcs);
    let held = r.array()?;
    let needed = match last {
        None => 0,
        Some(last) => match usize::try_from(last) {
            Ok(last) if last < held => last + 1,
            _ => {
                return Err(match held.checked_sub(1) {
                    Some(top) => format!("no arc {last}: the arcs given are 0 to {top}"),
                    None => format!("no arc {last}: no arcs given"),
                });
            }
        },
    };
    let mut xs: Vec<i64> = Vec::new();
    let mut ys: Vec<i64> = Vec::new();
    let mut starts = Vec::with_capacity(r.room(needed) + 1);
    let (mut x, mut y) = (0i64, 0i64);
    for _ in 0..needed {
        starts.push(xs.len());
        let n = r.array()?;
        if n % 2 != 0 {
            return Err("an arc by delta is (dx, dy, ...): an even length".into());
        }
        for _ in 0..n / 2 {
            // (a sum beyond 64 bits refused, never wrapped round)
            (x, y) = match (x.checked_add(r.int()?), y.checked_add(r.int()?)) {
                (Some(x), Some(y)) => (x, y),
                _ => return Err("a point of the arcs beyond 64 bits".into()),
            };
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
                let (a, b) = (starts[arc_at(i)], starts[arc_at(i) + 1]);
                let from = if j == 0 { 0 } else { 1 };
                for k in from..b - a {
                    if left == 0 {
                        break;
                    }
                    let at = if i >= 0 { a + k } else { b - 1 - k };
                    // (a difference beyond 64 bits refused, never wrapped round)
                    let (Some(dx), Some(dy)) = (xs[at].checked_sub(x0), ys[at].checked_sub(y0)) else {
                        return Err("a point's difference to the one before beyond 64 bits".into());
                    };
                    cbor_int(&mut out, dx);
                    cbor_int(&mut out, dy);
                    (x0, y0, left) = (xs[at], ys[at], left - 1);
                }
            }
        }
    }
    Ok(out)
}

/// An arc's index (~i: arc i backwards), whatever its number (~i64::MIN: i64::MAX)
fn arc(i: i64) -> u64 {
    (if i >= 0 { i } else { !i }).unsigned_abs()
}

/// An arc's index among those read (each one named is, its index a `usize` then)
fn arc_at(i: i64) -> usize {
    usize::try_from(arc(i)).unwrap_or(usize::MAX)
}

/// An arc's number of points
fn arc_len(starts: &[usize], i: i64) -> usize {
    starts[arc_at(i) + 1] - starts[arc_at(i)]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testing::C;

    /// The arcs: a square's south and east (0), its north and west (1), a triangle closed on
    /// itself (2); each point by delta from the one before, from one arc to the next
    fn arcs() -> Vec<u8> {
        let arc = |d: &[i64]| C::A(d.iter().map(|&v| C::I(v)).collect());
        C::A(vec![
            arc(&[0, 0, 10, 0, 0, 10]),
            arc(&[0, 0, -10, 0, 0, -10]),
            arc(&[0, 0, 5, 0, 0, 5, -5, -5]),
        ])
        .bytes()
    }

    fn items(places: &[&[&[i64]]]) -> Vec<u8> {
        C::A(
            places
                .iter()
                .map(|rings| {
                    C::A(
                        rings
                            .iter()
                            .map(|refs| C::A(refs.iter().map(|&i| C::I(i)).collect()))
                            .collect(),
                    )
                })
                .collect(),
        )
        .bytes()
    }

    /// The answer read back: each place's rings, each its numbers (by delta)
    fn read(bytes: &[u8]) -> Vec<Vec<Vec<i64>>> {
        let mut r = Reader::new(bytes);
        let places = (0..r.array().unwrap())
            .map(|_| {
                (0..r.array().unwrap())
                    .map(|_| (0..r.array().unwrap()).map(|_| r.int().unwrap()).collect())
                    .collect()
            })
            .collect();
        assert_eq!(r.array().err().unwrap(), "cbor: cut short");
        places
    }

    #[test]
    fn rings_from_their_arcs() {
        let out = arced(&arcs(), &items(&[&[&[0, 1]], &[&[-1, -2], &[2]]])).unwrap();
        assert_eq!(
            read(&out),
            [
                // (the square: arc 0's points, then arc 1's but its first and its last)
                vec![vec![0, 0, 10, 0, 0, 10, -10, 0]],
                vec![
                    // (both backwards: (10, 10), (10, 0), (0, 0), then (0, 10))
                    vec![10, 10, 0, -10, -10, 0, 0, 10],
                    // (a ring of one arc: its points but its last, the first again)
                    vec![0, 0, 5, 0, 0, 5],
                ],
            ]
        );
    }

    #[test]
    fn no_places() {
        assert_eq!(arced(&arcs(), &items(&[])).unwrap(), [0x80]);
        assert_eq!(read(&arced(&arcs(), &items(&[&[]])).unwrap()), [Vec::<Vec<i64>>::new()]);
    }

    #[test]
    fn arc_indices() {
        assert_eq!(arc(0), 0);
        assert_eq!(arc(3), 3);
        assert_eq!(arc(-1), 0);
        assert_eq!(arc(-4), 3);
        assert_eq!(arc(i64::MIN), i64::MAX.unsigned_abs());
        assert_eq!(arc_at(-4), 3);
    }
}
