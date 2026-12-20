//! Typst's arithmetic where it is its own

/// calc.pow(a, b) of a float by an int: typst_utils::Scalar::powi (LLVM's powidf2), E and 2 by
/// libm's exp and exp2
pub(crate) fn pow_int(a: f64, b: i32) -> f64 {
    if a == std::f64::consts::E {
        return libm::exp(b as f64);
    }
    if a == 2.0 {
        return libm::exp2(b as f64);
    }
    let (mut a, mut b) = (a, b);
    let recip = b < 0;
    let mut r = 1.0;
    loop {
        if (b & 1) != 0 {
            r *= a;
        }
        b /= 2;
        if b == 0 {
            break;
        }
        a *= a;
    }
    if recip {
        r = 1.0 / r;
    }
    if r.is_nan() { 0.0 } else { r }
}

/// calc.round(v) of a float: typst_utils::round_with_precision(v, 0)
pub(crate) fn round0(v: f64) -> f64 {
    if v.is_infinite() || v.is_nan() || v.abs() >= (1u64 << f64::MANTISSA_DIGITS) as f64 {
        return v;
    }
    let offset = libm::exp10(-0.0);
    (v / offset).round() * offset
}

/// calc.max(a, b): b only when greater
pub(crate) fn max2(a: f64, b: f64) -> f64 {
    if b > a { b } else { a }
}

/// calc.min(a, b): b only when less
pub(crate) fn min2(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}
