//! The answer, as Typst code

use std::fmt::Write;

/// What an answer holding a number not finite is refused with
pub(crate) const NOT_FINITE: &str = "a number not finite (NaN or infinite) in the answer";

/// An answer as Typst code, written as it is worked out: a tuple of tuples, its numbers checked
/// as they are written (one not finite, written `NaN` or `inf`, refused at the end: Typst's eval
/// would stop on a name it lacks, saying nothing of the call)
pub(crate) struct Answer {
    out: String,
    finite: bool,
}

impl Answer {
    /// An answer, its outer tuple open; `room` the bytes it is likely to take
    pub(crate) fn new(room: usize) -> Self {
        let mut out = String::with_capacity(room);
        out.push('(');
        Self { out, finite: true }
    }

    /// Its outer tuple closed: the answer, as bytes; refused when a number in it is not finite
    pub(crate) fn end(mut self) -> Result<Vec<u8>, String> {
        if !self.finite {
            return Err(NOT_FINITE.into());
        }
        self.out.push(')');
        Ok(self.out.into_bytes())
    }

    /// Code as it is (punctuation, `none`, `true,`)
    pub(crate) fn text(&mut self, text: &str) {
        self.out.push_str(text);
    }

    /// A tuple opened
    pub(crate) fn open(&mut self) {
        self.out.push('(');
    }

    /// A tuple closed, then a comma
    pub(crate) fn close(&mut self) {
        self.out.push_str("),");
    }

    /// A whole number of the plugin's own (a count, an index), then a comma
    pub(crate) fn count(&mut self, n: usize) {
        let _ = write!(self.out, "{n},");
    }

    /// A whole number of the plugin's own (a distance), then a comma
    pub(crate) fn whole(&mut self, n: i64) {
        let _ = write!(self.out, "{n},");
    }

    /// A length of the page, its raw value `v`: `v * r`, `r` a raw unit (`1pt / 127`), Typst's
    /// length exactly (a literal in points, `v / 127` pt, would be multiplied by 127 again, an
    /// ulp off)
    pub(crate) fn length(&mut self, v: f64) {
        self.finite &= v.is_finite();
        let _ = write!(self.out, "{v}*r");
    }

    /// A number: whole up to 1e15 written as an integer (Typst reads an integer back), else as a
    /// float, Rust's way (no exponent)
    pub(crate) fn number(&mut self, v: f64) {
        self.finite &= v.is_finite();
        if v == v.trunc() && v.abs() < 1e15 {
            let _ = write!(self.out, "{}", v as i64);
        } else {
            let _ = write!(self.out, "{v}");
        }
    }

    /// Points of the page, a line: `((x*r,y*r),...)`, then a comma
    pub(crate) fn line(&mut self, points: &[(f64, f64)]) {
        self.open();
        for &(x, y) in points {
            self.open();
            self.length(x);
            self.out.push(',');
            self.length(y);
            self.close();
        }
        self.close();
    }

    /// Lines of the page: `(line, ...)`, then a comma
    pub(crate) fn lines<L: AsRef<[(f64, f64)]>>(&mut self, lines: impl IntoIterator<Item = L>) {
        self.open();
        for l in lines {
            self.line(l.as_ref());
        }
        self.close();
    }

    /// A point of the atlas, its numbers as given: `(x,y)`
    pub(crate) fn spot(&mut self, (x, y): (f64, f64)) {
        self.out.push('(');
        self.number(x);
        self.out.push(',');
        self.number(y);
        self.out.push(')');
    }
}

/// A CBOR head: its major type and its argument, in the shortest width
pub(crate) fn head(out: &mut Vec<u8>, major: u8, n: u64) {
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

    /// What `write` writes in an answer, between its outer tuple's parentheses
    fn written(write: impl FnOnce(&mut Answer)) -> String {
        let mut out = Answer::new(0);
        write(&mut out);
        let answer = String::from_utf8(out.end().unwrap()).unwrap();
        answer[1..answer.len() - 1].to_string()
    }

    fn numbered(v: f64) -> String {
        let mut out = Answer::new(0);
        out.number(v);
        out.out[1..].to_string()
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
        assert_eq!(written(|a| a.length(12.7)), "12.7*r");
        assert_eq!(
            written(|a| a.line(&[(1.0, -2.5), (0.1, 3.0)])),
            "((1*r,-2.5*r),(0.1*r,3*r),),"
        );
        assert_eq!(written(|a| a.lines(&[vec![(0.0, 0.0)], vec![]])), "(((0*r,0*r),),(),),");
        assert_eq!(written(|a| a.spot((180.0, -0.25))), "(180,-0.25)");
        assert_eq!(written(|a| a.count(7)), "7,");
        assert_eq!(written(|a| a.whole(-2)), "-2,");
        assert_eq!(
            written(|a| {
                a.open();
                a.text("none,");
                a.close();
            }),
            "(none,),"
        );
    }

    /// A number not finite, a length or a number, anywhere in the answer: the answer refused
    #[test]
    fn a_number_not_finite_refuses_the_answer() {
        for v in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let mut out = Answer::new(0);
            out.line(&[(0.0, 0.0), (1.0, v)]);
            assert_eq!(out.end().err().unwrap(), NOT_FINITE);
            let mut out = Answer::new(0);
            out.number(v);
            out.spot((0.0, 0.0));
            assert_eq!(out.end().err().unwrap(), NOT_FINITE);
        }
        // (text of its own: no number, written as it is)
        assert_eq!(written(|a| a.text("none,")), "none,");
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
