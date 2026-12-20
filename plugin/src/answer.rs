//! The answer, as Typst code

use std::fmt::Write;

/// The answer, as bytes; refused, naming the call, when a number in it is not finite (written
/// `NaN`, `inf`: Typst's eval would stop on a name it lacks, saying nothing of the call)
pub(crate) fn finite(call: &str, out: String) -> Result<Vec<u8>, String> {
    if out.contains("NaN") || out.contains("inf") {
        return Err(format!("{call}: a number not finite (NaN or infinite) in the answer"));
    }
    Ok(out.into_bytes())
}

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

/// A CBOR head: its major type and its argument, in the shortest width
fn head(out: &mut Vec<u8>, major: u8, n: u64) {
    let m = major << 5;
    match n {
        0..=23 => out.push(m | n as u8),
        24..=0xff => out.extend([m | 24, n as u8]),
        0x100..=0xffff => {
            out.push(m | 25);
            out.extend((n as u16).to_be_bytes());
        }
        0x1_0000..=0xffff_ffff => {
            out.push(m | 26);
            out.extend((n as u32).to_be_bytes());
        }
        _ => {
            out.push(m | 27);
            out.extend(n.to_be_bytes());
        }
    }
}

/// Points as CBOR, each (x, y) in f64: Typst's floats exactly, read with `cbor`
pub(crate) fn cbor_points(points: &[(f64, f64)]) -> Vec<u8> {
    let mut out = Vec::with_capacity(points.len() * 19 + 9);
    head(&mut out, 4, points.len() as u64);
    for &(x, y) in points {
        out.push(0x82);
        out.push(0xfb);
        out.extend(x.to_bits().to_be_bytes());
        out.push(0xfb);
        out.extend(y.to_bits().to_be_bytes());
    }
    out
}

/// An array's head, as CBOR
pub(crate) fn cbor_array(out: &mut Vec<u8>, n: usize) {
    head(out, 4, n as u64);
}

/// A whole number, as CBOR (Typst reads an integer back)
pub(crate) fn cbor_int(out: &mut Vec<u8>, v: i64) {
    if v >= 0 {
        head(out, 0, v as u64);
    } else {
        head(out, 1, (-1 - v) as u64);
    }
}
