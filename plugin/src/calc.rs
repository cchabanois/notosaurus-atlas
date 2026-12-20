//! Typst's arithmetic where it is its own

use crate::P;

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

/// The least and the greatest of `values` from (lo, hi), as calc.min and calc.max fold them:
/// each value taken only when less (greater), a NaN never
pub(crate) fn range(from: (f64, f64), values: impl IntoIterator<Item = f64>) -> (f64, f64) {
    values.into_iter().fold(from, |(lo, hi), v| (min2(lo, v), max2(hi, v)))
}

/// Points' least and greatest x, from the first's (`range`); none of none
pub(crate) fn x_range(points: &[P]) -> Option<(f64, f64)> {
    let (&(x, _), rest) = points.split_first()?;
    Some(range((x, x), rest.iter().map(|q| q.0)))
}

/// Points' box (x0, y0, x1, y1), from the first's (`bounds_from`); none of none
pub(crate) fn bounds(points: &[P]) -> Option<[f64; 4]> {
    let (&(x, y), rest) = points.split_first()?;
    Some(bounds_from([x, y, x, y], rest.iter().copied()))
}

/// Points' box (x0, y0, x1, y1) from `from`'s, as calc.min and calc.max fold it (`range`'s,
/// both axes at once)
pub(crate) fn bounds_from(from: [f64; 4], points: impl IntoIterator<Item = P>) -> [f64; 4] {
    let [mut x0, mut y0, mut x1, mut y1] = from;
    for (x, y) in points {
        x0 = min2(x0, x);
        x1 = max2(x1, x);
        y0 = min2(y0, y);
        y1 = max2(y1, y);
    }
    [x0, y0, x1, y1]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testing::check_bits;

    #[test]
    fn pow_int_snapshot() {
        let mut got = Vec::new();
        for a in [
            0.0,
            -0.0,
            1.0,
            -1.5,
            0.1,
            std::f64::consts::E,
            2.0,
            0.5235987755982988,
            -1.2,
            3.0,
            1e-300,
        ] {
            for b in [0, 1, 2, 3, 6, 7, -1, -2, -6] {
                got.push(pow_int(a, b));
            }
        }
        check_bits("pow_int", &got, &POW_INT);
    }

    #[test]
    fn pow_int_cases() {
        // (E and 2 by libm's exp and exp2, not multiplied)
        assert_eq!(pow_int(std::f64::consts::E, 3).to_bits(), libm::exp(3.0).to_bits());
        assert_eq!(pow_int(2.0, -3), 0.125);
        // (0 to a negative power: an infinity, not NaN; NaN itself: 0)
        assert_eq!(pow_int(0.0, -1), f64::INFINITY);
        assert_eq!(pow_int(f64::NAN, 2), 0.0);
    }

    #[test]
    fn round0_snapshot() {
        let got: Vec<f64> = [
            0.0,
            -0.0,
            0.5,
            -0.5,
            1.5,
            2.5,
            -2.5,
            0.49999999999999994,
            123.456,
            -123.5,
            4503599627370495.5,
            9007199254740992.0,
            -9007199254740993.0,
            1e300,
            f64::INFINITY,
            f64::NEG_INFINITY,
        ]
        .iter()
        .map(|&v| round0(v))
        .collect();
        check_bits("round0", &got, &ROUND0);
        assert!(round0(f64::NAN).is_nan());
    }

    #[test]
    fn min_max_keep_the_first_when_equal() {
        // (calc.max(0.0, -0.0): the first; NaN never greater nor less)
        assert!(max2(0.0, -0.0).is_sign_positive());
        assert!(min2(-0.0, 0.0).is_sign_negative());
        assert_eq!(max2(1.0, f64::NAN), 1.0);
        assert!(max2(f64::NAN, 1.0).is_nan());
        assert_eq!(min2(1.0, f64::NAN), 1.0);
    }

    #[rustfmt::skip]
    const POW_INT: [u64; 99] = [
        0x3ff0000000000000, 0x0000000000000000, 0x0000000000000000, 0x0000000000000000,
        0x0000000000000000, 0x0000000000000000, 0x7ff0000000000000, 0x7ff0000000000000,
        0x7ff0000000000000, 0x3ff0000000000000, 0x8000000000000000, 0x0000000000000000,
        0x8000000000000000, 0x0000000000000000, 0x8000000000000000, 0xfff0000000000000,
        0x7ff0000000000000, 0x7ff0000000000000, 0x3ff0000000000000, 0x3ff0000000000000,
        0x3ff0000000000000, 0x3ff0000000000000, 0x3ff0000000000000, 0x3ff0000000000000,
        0x3ff0000000000000, 0x3ff0000000000000, 0x3ff0000000000000, 0x3ff0000000000000,
        0xbff8000000000000, 0x4002000000000000, 0xc00b000000000000, 0x4026c80000000000,
        0xc031160000000000, 0xbfe5555555555555, 0x3fdc71c71c71c71c, 0x3fb67980e0bf08c7,
        0x3ff0000000000000, 0x3fb999999999999a, 0x3f847ae147ae147c, 0x3f50624dd2f1a9fd,
        0x3eb0c6f7a0b5ed90, 0x3e7ad7f29abcaf4e, 0x4024000000000000, 0x4058ffffffffffff,
        0x412e847ffffffffb, 0x3ff0000000000000, 0x4005bf0a8b14576a, 0x401d8e64b8d4ddae,
        0x403415e5bf6fb106, 0x407936dc5690c08f, 0x409122885aaeddaa, 0x3fd78b56362cef38,
        0x3fc152aaa3bf81cc, 0x3f644e51f113d4d6, 0x3ff0000000000000, 0x4000000000000000,
        0x4010000000000000, 0x4020000000000000, 0x4050000000000000, 0x4060000000000000,
        0x3fe0000000000000, 0x3fd0000000000000, 0x3f90000000000000, 0x3ff0000000000000,
        0x3fe0c152382d7365, 0x3fd18bc4418cafe1, 0x3fc25fc45acc3764, 0x3f9519b7016b6842,
        0x3f8618a99ecc6027, 0x3ffe8ec8a4aeacc5, 0x400d2e354e672005, 0x404843cf9fe1caa6,
        0x3ff0000000000000, 0xbff3333333333333, 0x3ff70a3d70a3d70a, 0xbffba5e353f7ced9,
        0x4007e34b945308bb, 0xc00caa5ab1fd3dad, 0xbfeaaaaaaaaaaaab, 0x3fe638e38e38e38e,
        0x3fd56ef7ec55af3c, 0x3ff0000000000000, 0x4008000000000000, 0x4022000000000000,
        0x403b000000000000, 0x4086c80000000000, 0x40a1160000000000, 0x3fd5555555555555,
        0x3fbc71c71c71c71c, 0x3f567980e0bf08c7, 0x3ff0000000000000, 0x01a56e1fc2f8f359,
        0x0000000000000000, 0x0000000000000000, 0x0000000000000000, 0x0000000000000000,
        0x7e37e43c8800759b, 0x7ff0000000000000, 0x7ff0000000000000,
    ];
    #[rustfmt::skip]
    const ROUND0: [u64; 16] = [
        0x0000000000000000, 0x8000000000000000, 0x3ff0000000000000, 0xbff0000000000000,
        0x4000000000000000, 0x4008000000000000, 0xc008000000000000, 0x0000000000000000,
        0x405ec00000000000, 0xc05f000000000000, 0x4330000000000000, 0x4340000000000000,
        0xc340000000000000, 0x7e37e43c8800759c, 0x7ff0000000000000, 0xfff0000000000000,
    ];
}
