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
