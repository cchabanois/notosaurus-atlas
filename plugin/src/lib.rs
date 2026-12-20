//! notosaurus-atlas's geometry, as a Typst plugin: a layer's rings at once, each through the
//! map's projection (a long side cut every degree first), cut to the frame, put on the page and
//! thinned, as frame.typ's map-clip did in Typst; its seams found (meridian-sides, seam-side).
//!
//! Every number is worked out as Typst works it out: f64, the same operations in the same order,
//! Typst's own sin, cos and asin (the libm crate, at Typst's version), its powi, its round: the
//! page the same to the last digit. The answer is Typst code (lengths as Typst keeps them, raw,
//! written with every digit), read back with `eval`: the page's points never cast one by one in
//! Typst.

use std::collections::BTreeMap;
use std::fmt::Write;

use wasm_minimal_protocol::*;

initiate_protocol!();

type P = (f64, f64);

/// A point in Typst's raw lengths (typst-library's AbsUnit::Pt raw_scale)
const PT: f64 = 127.0;

// ---------------------------------------------------------------------------------------------
// CBOR, as Typst's cbor.encode writes it (definite lengths; floats in their shortest exact width)

struct Reader<'a> {
    b: &'a [u8],
    i: usize,
}

#[derive(Debug, Clone)]
enum V {
    Num(f64),
    Bool(bool),
    Null,
    Text(String),
    Arr(Vec<V>),
    Map(Vec<(String, V)>),
}

fn half(bits: u16) -> f64 {
    let sign = if bits & 0x8000 != 0 { -1.0 } else { 1.0 };
    let exp = ((bits >> 10) & 0x1f) as i32;
    let frac = (bits & 0x3ff) as f64;
    sign * match exp {
        0 => frac * 2f64.powi(-24),
        31 => {
            if frac == 0.0 {
                f64::INFINITY
            } else {
                f64::NAN
            }
        }
        e => (1.0 + frac / 1024.0) * 2f64.powi(e - 15),
    }
}

impl<'a> Reader<'a> {
    fn new(b: &'a [u8]) -> Self {
        Self { b, i: 0 }
    }

    fn byte(&mut self) -> Result<u8, String> {
        let v = *self.b.get(self.i).ok_or("cbor: cut short")?;
        self.i += 1;
        Ok(v)
    }

    fn uint(&mut self, n: usize) -> Result<u64, String> {
        let mut v = 0u64;
        for _ in 0..n {
            v = (v << 8) | self.byte()? as u64;
        }
        Ok(v)
    }

    /// (major type, additional information, argument)
    fn head(&mut self) -> Result<(u8, u8, u64), String> {
        let first = self.byte()?;
        let (major, ai) = (first >> 5, first & 0x1f);
        let arg = match ai {
            0..=23 => ai as u64,
            24 => self.uint(1)?,
            25 => self.uint(2)?,
            26 => self.uint(4)?,
            27 => self.uint(8)?,
            _ => return Err("cbor: indefinite length".into()),
        };
        Ok((major, ai, arg))
    }

    fn num_of(major: u8, ai: u8, arg: u64) -> Result<f64, String> {
        match (major, ai) {
            (0, _) => Ok(arg as f64),
            (1, _) => Ok((-1 - arg as i64) as f64),
            (7, 25) => Ok(half(arg as u16)),
            (7, 26) => Ok(f32::from_bits(arg as u32) as f64),
            (7, 27) => Ok(f64::from_bits(arg)),
            _ => Err(format!("cbor: a number expected, not major type {major}")),
        }
    }

    fn num(&mut self) -> Result<f64, String> {
        let (major, ai, arg) = self.head()?;
        Self::num_of(major, ai, arg)
    }

    fn array(&mut self) -> Result<usize, String> {
        match self.head()? {
            (4, _, n) => Ok(n as usize),
            (m, _, _) => Err(format!("cbor: an array expected, not major type {m}")),
        }
    }

    fn map(&mut self) -> Result<usize, String> {
        match self.head()? {
            (5, _, n) => Ok(n as usize),
            (m, _, _) => Err(format!("cbor: a dictionary expected, not major type {m}")),
        }
    }

    fn text(&mut self) -> Result<&'a str, String> {
        match self.head()? {
            (3, _, n) => {
                let s = self.b.get(self.i..self.i + n as usize).ok_or("cbor: cut short")?;
                self.i += n as usize;
                std::str::from_utf8(s).map_err(|e| e.to_string())
            }
            (m, _, _) => Err(format!("cbor: a string expected, not major type {m}")),
        }
    }

    /// none: true (and read)
    fn null(&mut self) -> bool {
        if self.b.get(self.i) == Some(&0xf6) {
            self.i += 1;
            true
        } else {
            false
        }
    }

    fn value(&mut self) -> Result<V, String> {
        let (major, ai, arg) = self.head()?;
        Ok(match major {
            0 | 1 => V::Num(Self::num_of(major, ai, arg)?),
            3 => {
                self.i -= 1 + match ai {
                    24 => 1,
                    25 => 2,
                    26 => 4,
                    27 => 8,
                    _ => 0,
                };
                V::Text(self.text()?.to_string())
            }
            4 => V::Arr((0..arg).map(|_| self.value()).collect::<Result<_, _>>()?),
            5 => V::Map(
                (0..arg)
                    .map(|_| Ok((self.text()?.to_string(), self.value()?)))
                    .collect::<Result<_, String>>()?,
            ),
            7 => match ai {
                20 => V::Bool(false),
                21 => V::Bool(true),
                22 | 23 => V::Null,
                _ => V::Num(Self::num_of(major, ai, arg)?),
            },
            _ => return Err(format!("cbor: major type {major} unexpected")),
        })
    }

    /// Points ((x, y), ...)
    fn points(&mut self) -> Result<Vec<P>, String> {
        let n = self.array()?;
        let mut out = Vec::with_capacity(n);
        for _ in 0..n {
            if self.array()? != 2 {
                return Err("a point is (x, y)".into());
            }
            out.push((self.num()?, self.num()?));
        }
        Ok(out)
    }
}

fn field<'v>(map: &'v [(String, V)], key: &str) -> Result<&'v V, String> {
    map.iter()
        .find(|(k, _)| k == key)
        .map(|(_, v)| v)
        .ok_or(format!("config: no {key}"))
}

fn num(map: &[(String, V)], key: &str) -> Result<f64, String> {
    match field(map, key)? {
        V::Num(v) => Ok(*v),
        _ => Err(format!("config: {key} is no number")),
    }
}

fn flag(map: &[(String, V)], key: &str) -> Result<bool, String> {
    match field(map, key)? {
        V::Bool(v) => Ok(*v),
        _ => Err(format!("config: {key} is no boolean")),
    }
}

// ---------------------------------------------------------------------------------------------
// Typst's arithmetic where it is its own

/// calc.pow(a, b) of a float by an int: typst_utils::Scalar::powi (LLVM's powidf2), E and 2 by
/// libm's exp and exp2
fn pow_int(a: f64, b: i32) -> f64 {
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
fn round0(v: f64) -> f64 {
    if v.is_infinite() || v.is_nan() || v.abs() >= (1u64 << f64::MANTISSA_DIGITS) as f64 {
        return v;
    }
    let offset = libm::exp10(-0.0);
    (v / offset).round() * offset
}

/// calc.max(a, b): b only when greater
fn max2(a: f64, b: f64) -> f64 {
    if b > a { b } else { a }
}

/// calc.min(a, b): b only when less
fn min2(a: f64, b: f64) -> f64 {
    if b < a { b } else { a }
}

// ---------------------------------------------------------------------------------------------
// The map

#[derive(Clone, Copy, PartialEq)]
enum Plane {
    Flat,
    Earth,
    Albers,
    Lambert,
    Polar,
}

struct Map {
    plane: Plane,
    curved: bool,
    pole: bool,
    sign: f64,
    s: f64,
    // the page: a point's place (thinned), its cell
    k: f64,
    x0: f64,
    y0: f64,
    unit: f64,
    step: f64,
    // the frame, a little beyond
    fx0: f64,
    fx1: f64,
    fy0: f64,
    fy1: f64,
    spans: Vec<f64>,
    full: f64,
    edge: f64,
    world_edge: bool,
    before_cell: f64,
    antipode: Option<P>,
    // the projection's constants
    rad: f64,
    deg: f64,
    big: f64,
    n: f64,
    c: f64,
    r0: f64,
    middle: f64,
    lon0: f64,
    sin1: f64,
    cos1: f64,
    a: [f64; 4],
    mm: f64,
}

impl Map {
    fn read(bytes: &[u8]) -> Result<Self, String> {
        let V::Map(m) = Reader::new(bytes).value()? else {
            return Err("config: a dictionary".into());
        };
        let V::Map(k) = field(&m, "consts")?.clone() else {
            return Err("config: consts".into());
        };
        let projection = match field(&m, "projection")? {
            V::Text(t) => t.clone(),
            _ => return Err("config: projection".into()),
        };
        let plane = if !flag(&m, "plane")? {
            Plane::Flat
        } else {
            match projection.as_str() {
                "equal-earth" => Plane::Earth,
                "albers" => Plane::Albers,
                "lambert" => Plane::Lambert,
                _ => Plane::Polar,
            }
        };
        let spans = match field(&m, "spans")? {
            V::Arr(a) => a
                .iter()
                .map(|v| {
                    if let V::Num(x) = v {
                        Ok(*x)
                    } else {
                        Err("config: spans".to_string())
                    }
                })
                .collect::<Result<_, _>>()?,
            _ => return Err("config: spans".into()),
        };
        let antipode = match field(&m, "antipode")? {
            V::Arr(a) if a.len() == 2 => match (&a[0], &a[1]) {
                (V::Num(x), V::Num(y)) => Some((*x, *y)),
                _ => return Err("config: antipode".into()),
            },
            _ => None,
        };
        Ok(Self {
            plane,
            curved: flag(&m, "curved")?,
            pole: flag(&m, "pole")?,
            sign: num(&m, "sign")?,
            s: num(&m, "s")?,
            k: num(&m, "k")?,
            x0: num(&m, "x0")?,
            y0: num(&m, "y0")?,
            unit: num(&m, "unit")?,
            step: num(&m, "step")?,
            fx0: num(&m, "fx0")?,
            fx1: num(&m, "fx1")?,
            fy0: num(&m, "fy0")?,
            fy1: num(&m, "fy1")?,
            spans,
            full: num(&m, "full")?,
            edge: num(&m, "edge")?,
            world_edge: flag(&m, "world-edge")?,
            before_cell: num(&m, "before-cell")?,
            antipode,
            rad: num(&k, "rad")?,
            deg: num(&k, "deg")?,
            big: num(&k, "big")?,
            n: num(&k, "n")?,
            c: num(&k, "c")?,
            r0: num(&k, "r0")?,
            middle: num(&k, "middle")?,
            lon0: num(&k, "lon0")?,
            sin1: num(&k, "sin1")?,
            cos1: num(&k, "cos1")?,
            a: [num(&k, "a1")?, num(&k, "a2")?, num(&k, "a3")?, num(&k, "a4")?],
            mm: num(&k, "mm")?,
        })
    }

    /// plane-of's flats: points on the projection's plane
    fn flats(&self, points: &[P]) -> Vec<P> {
        let (s, rad, big) = (self.s, self.rad, self.big);
        let mut out = Vec::with_capacity(points.len());
        match self.plane {
            Plane::Earth => {
                let ([a1, a2, a3, a4], mm) = (self.a, self.mm);
                for &(x, y) in points {
                    let t = libm::asin(mm * libm::sin(y / s * rad));
                    let (t2, t6) = (t * t, pow_int(t, 6));
                    out.push((
                        big * x / s * rad * libm::cos(t)
                            / (mm * (a1 + 3.0 * a2 * t2 + t6 * (7.0 * a3 + 9.0 * a4 * t2))),
                        big * t * (a1 + a2 * t2 + t6 * (a3 + a4 * t2)),
                    ));
                }
            }
            Plane::Albers => {
                let (n, c, r0, middle, lon0) = (self.n, self.c, self.r0, self.middle, self.lon0);
                for &(x, y) in points {
                    let d = x / s - lon0;
                    let t = n * (d - 360.0 * round0(d / 360.0)) * rad;
                    let r = max2(0.0, c - 2.0 * n * libm::sin(y / s * rad)).sqrt() / n;
                    out.push((big * r * libm::sin(t), middle * s + big * (r0 - r * libm::cos(t))));
                }
            }
            Plane::Lambert => {
                let (sin1, cos1, middle, lon0) = (self.sin1, self.cos1, self.middle, self.lon0);
                for &(x, y) in points {
                    let d = x / s - lon0;
                    let l = (d - 360.0 * round0(d / 360.0)) * rad;
                    let (sp, cp, cl) = (libm::sin(y / s * rad), libm::cos(y / s * rad), libm::cos(l));
                    let kk = (2.0 / max2(1e-9, 1.0 + sin1 * sp + cos1 * cp * cl)).sqrt();
                    out.push((
                        big * kk * cp * libm::sin(l),
                        middle * s + big * kk * (cos1 * sp - sin1 * cp * cl),
                    ));
                }
            }
            Plane::Polar | Plane::Flat => {
                let sign = self.sign;
                for &(x, y) in points {
                    let (r, a) = (90.0 * s - sign * y, x / s * self.deg);
                    out.push((r * libm::sin(a), -sign * r * libm::cos(a)));
                }
            }
        }
        out
    }

    /// map-projection's densified (closed): a long side cut every degree
    fn densified(&self, points: &[P]) -> Vec<P> {
        let s = self.s;
        let mut out = Vec::with_capacity(points.len());
        let n_pts = points.len();
        for i in 0..n_pts {
            let b = points[i];
            let a = points[(i + n_pts - 1) % n_pts];
            let n = (max2((b.0 - a.0).abs(), (b.1 - a.1).abs()) / s).ceil();
            let mut j = 1.0;
            while j < n {
                out.push((a.0 + (b.0 - a.0) * j / n, a.1 + (b.1 - a.1) * j / n));
                j += 1.0;
            }
            out.push(b);
        }
        out
    }

    /// map-clip's before: a curved plane's ring thinned on the atlas's grid; none round the
    /// antipode
    fn before(&self, points: &[P]) -> Vec<P> {
        if !self.curved {
            return points.to_vec();
        }
        if let Some((ax, ay)) = self.antipode
            && points.len() > 2
        {
            let (mut x0, mut x1, mut y0, mut y1) = (points[0].0, points[0].0, points[0].1, points[0].1);
            for &(x, y) in &points[1..] {
                x0 = min2(x0, x);
                x1 = max2(x1, x);
                y0 = min2(y0, y);
                y1 = max2(y1, y);
            }
            let full = self.full;
            if ay >= y0
                && ay <= y1
                && [-1.0, 0.0, 1.0]
                    .iter()
                    .any(|t| ax + t * full >= x0 && ax + t * full <= x1)
            {
                return Vec::new();
            }
        }
        let mut kept = Vec::new();
        let mut cell: Option<(f64, f64)> = None;
        for &(x, y) in points {
            let here = ((x / self.before_cell).floor(), (y / self.before_cell).floor());
            if cell != Some(here) {
                kept.push((x, y));
                cell = Some(here);
            }
        }
        kept
    }

    /// map-clip's thinned: on the page, one a cell for each run in it. A length as Typst keeps
    /// it: its raw value, a point 127 of them (`unit`, a length per atlas unit, raw); in points
    /// (`x / 1pt`) its raw value divided by 127, as Typst divides it
    fn thinned(&self, points: &[P]) -> Vec<P> {
        let (k, x0, y0, unit, step) = (self.k, self.x0, self.y0, self.unit, self.step);
        let mut kept: Vec<P> = Vec::new();
        let mut cell: Option<(f64, f64)> = None;
        for &(qx, qy) in points {
            let (x, y) = ((qx * k - x0) * unit, (y0 - qy) * unit);
            let (xp, yp) = (x / PT, y / PT);
            let here = ((xp / step).floor(), (yp / step).floor());
            if cell != Some(here) {
                kept.push((x, y));
                cell = Some(here);
            } else {
                let last = kept.last_mut().unwrap();
                let (lx, ly) = (last.0 / PT, last.1 / PT);
                if xp < lx || (xp == lx && yp < ly) {
                    *last = (x, y);
                }
            }
        }
        kept
    }

    fn clipped(&self, points: &[P]) -> Vec<P> {
        let mut p = cut(points, 0, self.fx0, true);
        if !p.is_empty() {
            p = cut(&p, 0, self.fx1, false);
        }
        if !p.is_empty() {
            p = cut(&p, 1, self.fy0, true);
        }
        if !p.is_empty() {
            p = cut(&p, 1, self.fy1, false);
        }
        p
    }

    /// map-clip's wrapped: on Equal Earth, a ring beyond the 180th meridian cut there, its part
    /// beyond moved round; none: the ring itself
    fn wrapped(&self, points: &[P]) -> Option<Vec<Vec<P>>> {
        if !self.world_edge || points.is_empty() {
            return None;
        }
        let edge = self.edge;
        let (mut lo, mut hi) = (points[0].0, points[0].0);
        for &(x, _) in &points[1..] {
            lo = min2(lo, x);
            hi = max2(hi, x);
        }
        if lo >= -edge && hi <= edge {
            return None;
        }
        let mut inner = cut(points, 0, -edge, true);
        if !inner.is_empty() {
            inner = cut(&inner, 0, edge, false);
        }
        let west = moved(&cut(points, 0, edge, true), -2.0 * edge);
        let east = moved(&cut(points, 0, -edge, false), 2.0 * edge);
        Some([inner, west, east].into_iter().filter(|p| p.len() >= 3).collect())
    }

    fn on_meridian(&self, x: f64) -> bool {
        (x.abs() - 180.0 * self.s).abs() <= 0.01 * self.s
    }

    /// geometry.typ's meridian-sides
    fn meridian_sides<'r>(&self, rings: impl Iterator<Item = &'r [P]>, out: &mut Vec<P>) {
        let (edge, near) = (180.0 * self.s, 0.01 * self.s);
        for points in rings {
            let n = points.len();
            for i in 0..n {
                let (a, b) = (points[i], points[(i + 1) % n]);
                if ((a.0.abs() - edge).abs() <= near) && ((b.0.abs() - edge).abs() <= near) && a.1 != b.1 {
                    out.push((min2(a.1, b.1), max2(a.1, b.1)));
                }
            }
        }
    }

    /// geometry.typ's seam-side
    fn seam_side(&self, a: P, b: P, sides: &[P]) -> bool {
        let side = (min2(a.1, b.1), max2(a.1, b.1));
        (self.on_meridian(a.0)
            && self.on_meridian(b.0)
            && side.0 < side.1
            && sides.iter().filter(|(lo, hi)| *lo < side.1 && side.0 < *hi).count() >= 2)
            || (self.pole && self.sign * a.1 >= 89.9 * self.s && self.sign * b.1 >= 89.9 * self.s)
    }

    /// one-ring's seams: each side's index
    fn seams(&self, points: &[P], sides: &[P]) -> Vec<usize> {
        let (near, n, edge) = (0.01 * self.s, points.len(), self.edge);
        let mut out = Vec::new();
        for i in 0..n {
            let (a, b) = (points[i], points[(i + 1) % n]);
            let both = (a.0.abs() - edge).abs() <= near && (b.0.abs() - edge).abs() <= near;
            if (self.pole || both) && self.seam_side(a, b, sides) {
                out.push(i);
            }
        }
        out
    }

    /// geometry.typ's copies
    fn copies(&self, b: Option<[f64; 4]>) -> Vec<f64> {
        if self.plane != Plane::Flat {
            return vec![0.0];
        }
        self.spans
            .iter()
            .copied()
            .filter(|d| match b {
                None => true,
                Some(b) => b[2] + d >= self.fx0 && b[0] + d <= self.fx1 && b[3] >= self.fy0 && b[1] <= self.fy1,
            })
            .collect()
    }
}

/// map-clip's cut: a ring cut to one side of the frame (Sutherland-Hodgman)
fn cut(points: &[P], axis: usize, bound: f64, low: bool) -> Vec<P> {
    let n = points.len();
    let mut out = Vec::with_capacity(n + 4);
    let get = |p: P| if axis == 0 { p.0 } else { p.1 };
    let at = |a: P, b: P| {
        if axis == 0 {
            (bound, a.1 + (b.1 - a.1) * (bound - a.0) / (b.0 - a.0))
        } else {
            (a.0 + (b.0 - a.0) * (bound - a.1) / (b.1 - a.1), bound)
        }
    };
    for i in 0..n {
        let b = points[i];
        let a = points[(i + n - 1) % n];
        let (va, vb) = (get(a), get(b));
        let (in_a, in_b) = if low {
            (va >= bound, vb >= bound)
        } else {
            (va <= bound, vb <= bound)
        };
        if in_b {
            if !in_a {
                out.push(at(a, b));
            }
            out.push(b);
        } else if in_a {
            out.push(at(a, b));
        }
    }
    out
}

fn moved(points: &[P], d: f64) -> Vec<P> {
    if d == 0.0 {
        return points.to_vec();
    }
    points.iter().map(|&(x, y)| (x + d, y)).collect()
}

// ---------------------------------------------------------------------------------------------
// The answer, as Typst code

/// A length of the page, its raw value `v`: `v * r`, `r` a raw unit (`1pt / 127`), Typst's length
/// exactly (a literal in points, `v / 127` pt, would be multiplied by 127 again, an ulp off)
fn length(out: &mut String, v: f64) {
    let _ = write!(out, "{v}*r");
}

fn number(out: &mut String, v: f64) {
    if v == v.trunc() && v.abs() < 1e15 {
        let _ = write!(out, "{}", v as i64);
    } else {
        let _ = write!(out, "{v}");
    }
}

struct Item {
    points: Vec<P>,
    b: Option<[f64; 4]>,
    group: Option<String>,
    sides: Option<Vec<P>>,
    least: f64,
}

fn read_items(bytes: &[u8]) -> Result<Vec<Item>, String> {
    let mut r = Reader::new(bytes);
    let n = r.array()?;
    let mut items = Vec::with_capacity(n);
    for _ in 0..n {
        let mut item = Item {
            points: Vec::new(),
            b: None,
            group: None,
            sides: None,
            least: 0.0,
        };
        for _ in 0..r.map()? {
            match r.text()? {
                "p" => item.points = r.points()?,
                "b" => {
                    if !r.null() {
                        if r.array()? != 4 {
                            return Err("a box is (x0, y0, x1, y1)".into());
                        }
                        item.b = Some([r.num()?, r.num()?, r.num()?, r.num()?]);
                    }
                }
                "g" => {
                    if !r.null() {
                        item.group = Some(match r.value()? {
                            V::Text(t) => t,
                            V::Num(v) => v.to_string(),
                            _ => return Err("a group is a string or a number".into()),
                        });
                    }
                }
                "sd" => {
                    if !r.null() {
                        item.sides = Some(r.points()?);
                    }
                }
                "l" => item.least = r.num()?,
                other => return Err(format!("an item has no {other}")),
            }
        }
        items.push(item);
    }
    Ok(items)
}

/// Rings as `ring` draws them, a layer's at once: `config` the map (map-clip's), `items` the
/// rings (p: points, b: box or none, g: its group, whose rings' sides along the 180th meridian
/// are its own (meridian-sides), or sd: those sides, or neither: its own; l: the least it is
/// drawn from, raw). For each, its parts (wrapped's: the ring itself, but on Equal Earth
/// across the 180th meridian), each (drawn: ((d, points on the page), ...), seams: each seam's
/// index, its points when not the ring's own and it has seams, else none)
#[wasm_func]
pub fn rings(config: &[u8], items: &[u8]) -> Result<Vec<u8>, String> {
    let map = Map::read(config)?;
    let items = read_items(items)?;
    // (each group's sides, of all its rings)
    let mut groups: BTreeMap<&str, Vec<P>> = BTreeMap::new();
    for item in &items {
        if let Some(g) = &item.group {
            map.meridian_sides(
                std::iter::once(item.points.as_slice()),
                groups.entry(g.as_str()).or_default(),
            );
        }
    }
    let mut out = String::with_capacity(items.iter().map(|i| i.points.len()).sum::<usize>() * 24 + 16);
    out.push('(');
    for item in &items {
        let parts = map.wrapped(&item.points);
        let own = parts.is_none();
        let parts: Vec<&[P]> = match &parts {
            None => vec![item.points.as_slice()],
            Some(p) => p.iter().map(|p| p.as_slice()).collect(),
        };
        out.push('(');
        for part in parts {
            let mut own_sides = Vec::new();
            let sides: &[P] = if let Some(sd) = &item.sides {
                sd
            } else if let Some(g) = &item.group {
                &groups[g.as_str()]
            } else {
                map.meridian_sides(std::iter::once(part), &mut own_sides);
                &own_sides
            };
            let seams = map.seams(part, sides);
            out.push_str("((");
            for d in map.copies(item.b) {
                let kept = if map.plane != Plane::Flat {
                    map.thinned(&map.clipped(&map.flats(&map.densified(&map.before(part)))))
                } else {
                    map.thinned(&map.clipped(&moved(part, d)))
                };
                let seen = item.least == 0.0
                    || kept.len() >= 3 && {
                        let (mut x0, mut x1, mut y0, mut y1) = (kept[0].0, kept[0].0, kept[0].1, kept[0].1);
                        for &(x, y) in &kept[1..] {
                            x0 = x0.min(x);
                            x1 = x1.max(x);
                            y0 = y0.min(y);
                            y1 = y1.max(y);
                        }
                        x1 - x0 >= item.least || y1 - y0 >= item.least
                    };
                if kept.len() >= 3 && seen {
                    out.push('(');
                    number(&mut out, d);
                    out.push_str(", (");
                    for (x, y) in kept {
                        out.push('(');
                        length(&mut out, x);
                        out.push(',');
                        length(&mut out, y);
                        out.push_str("),");
                    }
                    out.push_str(")),");
                }
            }
            out.push_str("), (");
            for i in &seams {
                let _ = write!(out, "{i},");
            }
            out.push_str("), ");
            if own || seams.is_empty() {
                out.push_str("none");
            } else {
                out.push('(');
                for &(x, y) in part {
                    out.push('(');
                    number(&mut out, x);
                    out.push(',');
                    number(&mut out, y);
                    out.push_str("),");
                }
                out.push(')');
            }
            out.push_str("),");
        }
        out.push_str("),");
    }
    out.push(')');
    Ok(out.into_bytes())
}
