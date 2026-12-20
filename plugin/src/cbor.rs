//! CBOR, as Typst's cbor.encode writes it (definite lengths; floats in their shortest exact width)

use crate::P;

pub(crate) struct Reader<'a> {
    b: &'a [u8],
    i: usize,
    // (how deep `value` is within arrays and dictionaries)
    depth: usize,
}

/// The most arrays and dictionaries a value lies within (a config's are two or three deep): a
/// deeper one refused, never read down to the stack's end
const DEEPEST: usize = 64;

/// The longest an array, a dictionary or a string may be, whatever the target: a length of 2^32
/// or more refused here as in WebAssembly, where a `usize` is 32 bits (never cut to its low bits,
/// another length read silently)
const LONGEST: u64 = u32::MAX as u64;

/// A length read: within `LONGEST`, as a `usize`
fn length(n: u64) -> Result<usize, String> {
    if n > LONGEST {
        return Err(format!("cbor: a length of {n}, more than {LONGEST}"));
    }
    usize::try_from(n).map_err(|_| format!("cbor: a length of {n}, more than this machine holds"))
}

/// A CBOR integer as a whole number of Typst (64 bits, signed): major type 0 `arg`, 1 `-1 - arg`;
/// one beyond them refused, never wrapped round (2^64 - 1 read as -1)
fn whole(major: u8, arg: u64) -> Result<i64, String> {
    let v =
        i64::try_from(arg).map_err(|_| format!("cbor: a whole number beyond 64 bits (major type {major}, {arg})"))?;
    Ok(if major == 0 { v } else { -1 - v })
}

#[derive(Debug, Clone)]
pub(crate) enum V {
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
    pub(crate) fn new(b: &'a [u8]) -> Self {
        Self { b, i: 0, depth: 0 }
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
            (0 | 1, _) => Ok(whole(major, arg)? as f64),
            (7, 25) => Ok(half(arg as u16)),
            (7, 26) => Ok(f32::from_bits(arg as u32) as f64),
            (7, 27) => Ok(f64::from_bits(arg)),
            _ => Err(format!("cbor: a number expected, not major type {major}")),
        }
    }

    /// Room for `n` values read from here: at most as many as the bytes left (each a byte at
    /// least), a corrupt length never reserved whole
    pub(crate) fn room(&self, n: usize) -> usize {
        n.min(self.b.len().saturating_sub(self.i))
    }

    pub(crate) fn num(&mut self) -> Result<f64, String> {
        let (major, ai, arg) = self.head()?;
        Self::num_of(major, ai, arg)
    }

    pub(crate) fn array(&mut self) -> Result<usize, String> {
        match self.head()? {
            (4, _, n) => length(n),
            (m, _, _) => Err(format!("cbor: an array expected, not major type {m}")),
        }
    }

    pub(crate) fn map(&mut self) -> Result<usize, String> {
        match self.head()? {
            (5, _, n) => length(n),
            (m, _, _) => Err(format!("cbor: a dictionary expected, not major type {m}")),
        }
    }

    pub(crate) fn text(&mut self) -> Result<&'a str, String> {
        match self.head()? {
            (3, _, n) => self.text_of(n),
            (m, _, _) => Err(format!("cbor: a string expected, not major type {m}")),
        }
    }

    /// A string's `n` bytes, its head read
    fn text_of(&mut self, n: u64) -> Result<&'a str, String> {
        let end = self.i.saturating_add(length(n)?);
        let s = self.b.get(self.i..end).ok_or("cbor: cut short")?;
        self.i = end;
        std::str::from_utf8(s).map_err(|e| format!("cbor: a string not UTF-8 ({e})"))
    }

    /// none: true (and read)
    pub(crate) fn null(&mut self) -> bool {
        if self.b.get(self.i) == Some(&0xf6) {
            self.i += 1;
            true
        } else {
            false
        }
    }

    pub(crate) fn value(&mut self) -> Result<V, String> {
        let (major, ai, arg) = self.head()?;
        Ok(match major {
            0 | 1 => V::Num(Self::num_of(major, ai, arg)?),
            3 => V::Text(self.text_of(arg)?.to_string()),
            4 | 5 => {
                if self.depth == DEEPEST {
                    return Err(format!("cbor: arrays and dictionaries more than {DEEPEST} deep"));
                }
                self.depth += 1;
                let n = length(arg)?;
                let v = if major == 4 {
                    V::Arr((0..n).map(|_| self.value()).collect::<Result<_, _>>()?)
                } else {
                    V::Map(
                        (0..n)
                            .map(|_| Ok((self.text()?.to_string(), self.value()?)))
                            .collect::<Result<_, String>>()?,
                    )
                };
                self.depth -= 1;
                v
            }
            7 => match ai {
                20 => V::Bool(false),
                21 => V::Bool(true),
                22 | 23 => V::Null,
                _ => V::Num(Self::num_of(major, ai, arg)?),
            },
            _ => return Err(format!("cbor: major type {major} unexpected")),
        })
    }

    /// Points ((x, y), ...), or a ring or a line as the atlas's files store it, by delta (x, y,
    /// dx, dy, ...: its first point, then each point's difference to the one before), read back
    /// here (data.typ's points-of, the same sums: Typst never reads back what only the plugin
    /// reads)
    pub(crate) fn points(&mut self) -> Result<Vec<P>, String> {
        let n = self.array()?;
        if n > 0 && self.b.get(self.i).is_some_and(|b| b >> 5 != 4) {
            if n % 2 != 0 {
                return Err("a ring stored by delta is (x, y, dx, dy, ...)".into());
            }
            let mut out = Vec::with_capacity(self.room(n / 2));
            let (mut x, mut y) = (0.0, 0.0);
            for _ in 0..n / 2 {
                x += self.num()?;
                y += self.num()?;
                out.push((x, y));
            }
            return Ok(out);
        }
        let mut out = Vec::with_capacity(self.room(n));
        for _ in 0..n {
            if self.array()? != 2 {
                return Err("a point is (x, y)".into());
            }
            out.push((self.num()?, self.num()?));
        }
        Ok(out)
    }

    /// A whole number (an arc's, a ring's arcs: CBOR's integers)
    pub(crate) fn int(&mut self) -> Result<i64, String> {
        // (most of them a byte or two: read here, the head's general way the rest)
        if let Some(&first) = self.b.get(self.i) {
            match first {
                0x00..=0x17 => {
                    self.i += 1;
                    return Ok(first as i64);
                }
                0x20..=0x37 => {
                    self.i += 1;
                    return Ok(-1 - (first - 0x20) as i64);
                }
                0x18 | 0x38 if self.i + 1 < self.b.len() => {
                    let v = self.b[self.i + 1] as i64;
                    self.i += 2;
                    return Ok(if first == 0x18 { v } else { -1 - v });
                }
                _ => {}
            }
        }
        match self.head()? {
            (m @ (0 | 1), _, v) => whole(m, v),
            (m, _, _) => Err(format!("cbor: a whole number expected, not major type {m}")),
        }
    }

    /// Lines: points each
    pub(crate) fn lines(&mut self) -> Result<Vec<Vec<P>>, String> {
        let n = self.array()?;
        (0..n).map(|_| self.points()).collect()
    }

    /// An array's items, each read by `item`
    pub(crate) fn each(&mut self, mut item: impl FnMut(&mut Self) -> Result<(), String>) -> Result<(), String> {
        for _ in 0..self.array()? {
            item(self)?;
        }
        Ok(())
    }

    /// A dictionary's entries, each read by `entry` (its key, the reader at its value), which
    /// answers whether it knows the key: one it doesn't, refused, `none` then the key (`"a shape
    /// has no"`: "a shape has no x")
    pub(crate) fn dict(
        &mut self,
        none: &str,
        mut entry: impl FnMut(&'a str, &mut Self) -> Result<bool, String>,
    ) -> Result<(), String> {
        for _ in 0..self.map()? {
            let key = self.text()?;
            if !entry(key, self)? {
                return Err(format!("{none} {key}"));
            }
        }
        Ok(())
    }

    /// A box (x0, y0, x1, y1) or none
    pub(crate) fn bounds(&mut self) -> Result<Option<[f64; 4]>, String> {
        if self.null() {
            return Ok(None);
        }
        if self.array()? != 4 {
            return Err("a box is (x0, y0, x1, y1)".into());
        }
        Ok(Some([self.num()?, self.num()?, self.num()?, self.num()?]))
    }
}

/// A config's settings, a dictionary read whole (`value`'s), each key read by name: one it lacks
/// refused, named; one left unread refused too (`end`): a config holds what its reader reads,
/// nothing else, never a setting taken for 0 or false nor one sent for nothing
pub(crate) struct Settings<'v> {
    /// What a refusal names them by: `config`, `config: page`
    name: String,
    entries: &'v [(String, V)],
    read: Vec<bool>,
}

impl<'v> Settings<'v> {
    /// `value`'s dictionary, named `name`
    pub(crate) fn new(name: String, value: &'v V) -> Result<Self, String> {
        let V::Map(entries) = value else {
            return Err(format!("{name}: a dictionary expected"));
        };
        Ok(Self {
            name,
            entries,
            read: vec![false; entries.len()],
        })
    }

    /// Its value at `key`: none, refused
    pub(crate) fn field(&mut self, key: &str) -> Result<&'v V, String> {
        let i = self
            .entries
            .iter()
            .position(|(k, _)| k == key)
            .ok_or_else(|| format!("{}: no {key}", self.name))?;
        self.read[i] = true;
        Ok(&self.entries[i].1)
    }

    /// Its number at `key`
    pub(crate) fn num(&mut self, key: &str) -> Result<f64, String> {
        match self.field(key)? {
            V::Num(v) => Ok(*v),
            _ => Err(format!("{}: {key} is no number", self.name)),
        }
    }

    /// Its boolean at `key`
    pub(crate) fn flag(&mut self, key: &str) -> Result<bool, String> {
        match self.field(key)? {
            V::Bool(v) => Ok(*v),
            _ => Err(format!("{}: {key} is no boolean", self.name)),
        }
    }

    /// Its settings at `key`, a dictionary of their own (a config's level: `config: page`)
    pub(crate) fn level(&mut self, key: &str) -> Result<Settings<'v>, String> {
        let value = self.field(key)?;
        Settings::new(format!("{}: {key}", self.name), value)
    }

    /// What a refusal of one of them says first (`config: page: `)
    pub(crate) fn wrong(&self, what: &str) -> String {
        format!("{}: {what}", self.name)
    }

    /// All read: a key left unread refused, named
    pub(crate) fn end(self) -> Result<(), String> {
        match self.read.iter().position(|read| !read) {
            Some(i) => Err(format!("{}: unknown key {}", self.name, self.entries[i].0)),
            None => Ok(()),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testing::C;

    #[test]
    fn half_floats() {
        assert_eq!(half(0x3c00), 1.0);
        assert_eq!(half(0xc000), -2.0);
        assert_eq!(half(0x3555), 0.333251953125);
        assert_eq!(half(0x7bff), 65504.0);
        // (subnormal: the least, the greatest)
        assert_eq!(half(0x0001), 2f64.powi(-24));
        assert_eq!(half(0x03ff), 1023.0 * 2f64.powi(-24));
        assert_eq!(half(0x0400), 2f64.powi(-14));
        // (zeros, infinities, NaN)
        assert_eq!(half(0x0000).to_bits(), 0.0f64.to_bits());
        assert_eq!(half(0x8000).to_bits(), (-0.0f64).to_bits());
        assert_eq!(half(0x7c00), f64::INFINITY);
        assert_eq!(half(0xfc00), f64::NEG_INFINITY);
        assert!(half(0x7e00).is_nan());
        assert!(half(0xfc01).is_nan());
    }

    #[test]
    fn numbers_of_every_width() {
        let mut r = Reader::new(&[
            0x17, 0x18, 0xff, 0x20, 0x38, 0xff, 0x19, 0x01, 0x00, 0xf9, 0x3c, 0x00, 0xfa, 0x3f, 0xc0, 0x00, 0x00,
        ]);
        let got: Vec<f64> = (0..6).map(|_| r.num().unwrap()).collect();
        assert_eq!(got, [23.0, 255.0, -1.0, -256.0, 256.0, 1.0]);
        assert_eq!(r.num().unwrap(), 1.5);
        assert_eq!(r.num().err().unwrap(), "cbor: cut short");
        let f = C::F(0.1).bytes();
        assert_eq!(Reader::new(&f).num().unwrap().to_bits(), 0.1f64.to_bits());
        assert!(Reader::new(&[0x60]).num().is_err());
        assert_eq!(Reader::new(&[0x9f]).array().err().unwrap(), "cbor: indefinite length");
    }

    #[test]
    fn whole_numbers() {
        let bytes = [
            0x00, 0x17, 0x18, 0x18, 0x18, 0xff, 0x20, 0x37, 0x38, 0x00, 0x38, 0xff, 0x19, 0x12, 0x34, 0x39, 0x12, 0x34,
            0x1a, 0x00, 0x01, 0x00, 0x00, 0x3b, 0x7f, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff,
        ];
        let mut r = Reader::new(&bytes);
        let got: Vec<i64> = (0..11).map(|_| r.int().unwrap()).collect();
        assert_eq!(got, [0, 23, 24, 255, -1, -24, -1, -256, 0x1234, -0x1235, 0x10000]);
        assert_eq!(r.int().unwrap(), i64::MIN);
        // (a byte's head cut short: the general way's error; a float: refused)
        assert_eq!(Reader::new(&[0x18]).int().err().unwrap(), "cbor: cut short");
        assert!(Reader::new(&[0xf9, 0x3c, 0x00]).int().is_err());
    }

    #[test]
    fn points_as_pairs_or_by_delta() {
        let pairs = C::A(vec![C::A(vec![C::F(1.5), C::I(2)]), C::A(vec![C::I(-3), C::F(4.25)])]);
        assert_eq!(
            Reader::new(&pairs.bytes()).points().unwrap(),
            [(1.5, 2.0), (-3.0, 4.25)]
        );
        // (by delta: x, y, dx, dy, ...; its sums as data.typ's points-of, in order)
        let delta = C::A(vec![C::F(0.1), C::I(10), C::F(0.2), C::I(-3), C::I(1), C::I(1)]);
        let got = Reader::new(&delta.bytes()).points().unwrap();
        assert_eq!(got, [(0.1, 10.0), (0.1 + 0.2, 7.0), (0.1 + 0.2 + 1.0, 8.0)]);
        assert_eq!(got[1].0.to_bits(), 0.30000000000000004f64.to_bits());
        // (a half float by delta)
        assert_eq!(
            Reader::new(&[0x82, 0xf9, 0x3c, 0x00, 0x01]).points().unwrap(),
            [(1.0, 1.0)]
        );
        assert!(Reader::new(&[0x80]).points().unwrap().is_empty());
        assert_eq!(
            Reader::new(&C::A(vec![C::I(1), C::I(2), C::I(3)]).bytes())
                .points()
                .err()
                .unwrap(),
            "a ring stored by delta is (x, y, dx, dy, ...)"
        );
        assert_eq!(
            Reader::new(&C::A(vec![C::A(vec![C::I(1)])]).bytes())
                .points()
                .err()
                .unwrap(),
            "a point is (x, y)"
        );
        // (lines: each its own way)
        let lines = C::A(vec![pairs, delta, C::A(vec![])]);
        let got = Reader::new(&lines.bytes()).lines().unwrap();
        assert_eq!(got.iter().map(Vec::len).collect::<Vec<_>>(), [2, 3, 0]);
    }

    #[test]
    fn values_and_settings() {
        let long = "a key of more than twenty-three bytes";
        let bytes = C::M(vec![
            ("n", C::F(-2.5)),
            ("t", C::B(true)),
            ("f", C::B(false)),
            ("s", C::T("lambert")),
            ("a", C::A(vec![C::I(1), C::I(-2)])),
            ("long", C::T("a key of more than twenty-three bytes")),
            ("level", C::M(vec![("x", C::I(1)), ("y", C::I(2))])),
        ])
        .bytes();
        let value = Reader::new(&bytes).value().unwrap();
        let mut m = Settings::new("config".into(), &value).unwrap();
        assert_eq!(m.num("n").unwrap(), -2.5);
        assert!(m.flag("t").unwrap());
        assert!(!m.flag("f").unwrap());
        assert!(matches!(m.field("s").unwrap(), V::Text(t) if t == "lambert"));
        assert!(matches!(m.field("a").unwrap(), V::Arr(a) if a.len() == 2));
        assert_eq!(m.field("z").err().unwrap(), "config: no z");
        assert_eq!(m.num("t").err().unwrap(), "config: t is no number");
        assert_eq!(m.flag("n").err().unwrap(), "config: n is no boolean");
        // (a level: its own settings, named by it; each key left unread refused)
        let mut level = m.level("level").unwrap();
        assert_eq!(level.num("x").unwrap(), 1.0);
        assert_eq!(level.num("z").err().unwrap(), "config: level: no z");
        assert_eq!(level.end().err().unwrap(), "config: level: unknown key y");
        assert_eq!(m.end().err().unwrap(), "config: unknown key long");
        let mut m = Settings::new("config".into(), &value).unwrap();
        for key in ["n", "t", "f", "s", "a", "long", "level"] {
            m.field(key).unwrap();
        }
        assert!(m.end().is_ok());
        assert!(
            matches!(Settings::new("config".into(), &value).unwrap().field("long").unwrap(), V::Text(t) if t == long)
        );
        assert_eq!(
            Settings::new("config".into(), &V::Null).err().unwrap(),
            "config: a dictionary expected"
        );
        assert!(matches!(Reader::new(&[0xf6]).value().unwrap(), V::Null));
        assert!(matches!(Reader::new(&[0xf7]).value().unwrap(), V::Null));
        assert!(Reader::new(&[0xc0]).value().is_err());
    }

    #[test]
    fn bounds_or_none() {
        assert_eq!(Reader::new(&[0xf6]).bounds().unwrap(), None);
        let b = C::A(vec![C::I(0), C::I(1), C::F(2.5), C::I(3)]).bytes();
        assert_eq!(Reader::new(&b).bounds().unwrap(), Some([0.0, 1.0, 2.5, 3.0]));
        assert!(Reader::new(&C::A(vec![C::I(0)]).bytes()).bounds().is_err());
        let mut r = Reader::new(&[0xf6, 0x01]);
        assert!(r.null());
        assert!(!r.null());
        assert_eq!(r.num().unwrap(), 1.0);
    }
}
