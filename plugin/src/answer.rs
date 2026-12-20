//! The answer, as Typst code

use std::fmt::Write;

/// What an answer holding a number not finite is refused with
pub(crate) const NOT_FINITE: &str = "a number not finite (NaN or infinite) in the answer";

/// The answer, as bytes; refused when a number in it is not finite (written `NaN`, `inf`: Typst's
/// eval would stop on a name it lacks, saying nothing of the call)
pub(crate) fn finite(out: String) -> Result<Vec<u8>, String> {
    if out.contains("NaN") || out.contains("inf") {
        return Err(NOT_FINITE.into());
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cbor::Reader;

    fn numbered(v: f64) -> String {
        let mut out = String::new();
        number(&mut out, v);
        out
    }

    #[test]
    fn numbers_as_typst_reads_them() {
        assert_eq!(numbered(0.0), "0");
        // (-0.0 a whole number: 0, its sign lost)
        assert_eq!(numbered(-0.0), "0");
        assert_eq!(numbered(-3.0), "-3");
        assert_eq!(numbered(0.5), "0.5");
        assert_eq!(numbered(-1e-7), "-0.0000001");
        assert_eq!(numbered(0.1 + 0.2), "0.30000000000000004");
        // (whole up to 1e15 written as integers; from 1e15 on as floats, Rust's way: no exponent)
        assert_eq!(numbered(999999999999999.0), "999999999999999");
        assert_eq!(numbered(-999999999999999.0), "-999999999999999");
        assert_eq!(numbered(1e15), "1000000000000000");
        assert_eq!(numbered(1e300).len(), 301);
        assert_eq!(numbered(f64::INFINITY), "inf");
        assert_eq!(numbered(f64::NAN), "NaN");
    }

    #[test]
    fn lengths_lines_spots() {
        let mut out = String::new();
        length(&mut out, 12.7);
        assert_eq!(out, "12.7*r");
        let mut out = String::new();
        line(&mut out, &[(1.0, -2.5), (0.1, 3.0)]);
        assert_eq!(out, "((1*r,-2.5*r),(0.1*r,3*r),),");
        let mut out = String::new();
        lines(&mut out, &[vec![(0.0, 0.0)], vec![]]);
        assert_eq!(out, "(((0*r,0*r),),(),),");
        let mut out = String::new();
        spot(&mut out, (180.0, -0.25));
        assert_eq!(out, "(180,-0.25)");
    }

    #[test]
    fn cbor_heads_in_their_shortest_width() {
        for (n, len) in [
            (0, 1),
            (23, 1),
            (24, 2),
            (255, 2),
            (256, 3),
            (65535, 3),
            (65536, 5),
            (u32::MAX as usize, 5),
            (1 << 32, 9),
        ] {
            let mut out = Vec::new();
            cbor_array(&mut out, n);
            assert_eq!(out.len(), len, "{n}");
            // (read back up to 2^32 - 1: a longer length refused, as in WebAssembly)
            if n <= u32::MAX as usize {
                assert_eq!(Reader::new(&out).array().unwrap(), n);
            } else {
                assert!(Reader::new(&out).array().is_err());
            }
        }
        for v in [0, 23, 24, -1, -24, -25, -256, -257, 65536, -65537, i64::MAX, i64::MIN] {
            let mut out = Vec::new();
            cbor_int(&mut out, v);
            assert_eq!(Reader::new(&out).int().unwrap(), v, "{v}");
        }
        let points = [(0.1, -0.0), (f64::MAX, f64::MIN_POSITIVE)];
        let got = Reader::new(&cbor_points(&points)).points().unwrap();
        assert_eq!(got.len(), 2);
        for (a, b) in got.iter().zip(points) {
            assert_eq!((a.0.to_bits(), a.1.to_bits()), (b.0.to_bits(), b.1.to_bits()));
        }
    }
}
