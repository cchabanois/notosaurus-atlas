//! The answer, as Typst code

use std::fmt::Write;

/// A length of the page, its raw value `v`: `v * r`, `r` a raw unit (`1pt / 127`), Typst's length
/// exactly (a literal in points, `v / 127` pt, would be multiplied by 127 again, an ulp off)
pub(crate) fn length(out: &mut String, v: f64) {
    let _ = write!(out, "{v}*r");
}

pub(crate) fn number(out: &mut String, v: f64) {
    if v == v.trunc() && v.abs() < 1e15 {
        let _ = write!(out, "{}", v as i64);
    } else {
        let _ = write!(out, "{v}");
    }
}

/// Points of the page, a line: `((x*r,y*r),...)`, then a comma
pub(crate) fn line(out: &mut String, points: &[(f64, f64)]) {
    out.push('(');
    for &(x, y) in points {
        out.push('(');
        length(out, x);
        out.push(',');
        length(out, y);
        out.push_str("),");
    }
    out.push_str("),");
}

/// Lines of the page: `(line, ...)`, then a comma
pub(crate) fn lines(out: &mut String, lines: &[Vec<(f64, f64)>]) {
    out.push('(');
    for l in lines {
        line(out, l);
    }
    out.push_str("),");
}

/// A point of the atlas, its numbers as given: `(x,y)`
pub(crate) fn spot(out: &mut String, (x, y): (f64, f64)) {
    out.push('(');
    number(out, x);
    out.push(',');
    number(out, y);
    out.push(')');
}

/// Points as CBOR, each (x, y) in f64: Typst's floats exactly, read with `cbor`
pub(crate) fn cbor_points(points: &[(f64, f64)]) -> Vec<u8> {
    let mut out = Vec::with_capacity(points.len() * 19 + 9);
    let n = points.len() as u64;
    match n {
        0..=23 => out.push(0x80 | n as u8),
        24..=0xff => out.extend([0x98, n as u8]),
        0x100..=0xffff => {
            out.push(0x99);
            out.extend((n as u16).to_be_bytes());
        }
        0x1_0000..=0xffff_ffff => {
            out.push(0x9a);
            out.extend((n as u32).to_be_bytes());
        }
        _ => {
            out.push(0x9b);
            out.extend(n.to_be_bytes());
        }
    }
    for &(x, y) in points {
        out.push(0x82);
        out.push(0xfb);
        out.extend(x.to_bits().to_be_bytes());
        out.push(0xfb);
        out.extend(y.to_bits().to_be_bytes());
    }
    out
}
