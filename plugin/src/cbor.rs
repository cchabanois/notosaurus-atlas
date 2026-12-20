//! CBOR, as Typst's cbor.encode writes it (definite lengths; floats in their shortest exact width)

use crate::P;

pub(crate) struct Reader<'a> {
    b: &'a [u8],
    i: usize,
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

    pub(crate) fn num(&mut self) -> Result<f64, String> {
        let (major, ai, arg) = self.head()?;
        Self::num_of(major, ai, arg)
    }

    pub(crate) fn array(&mut self) -> Result<usize, String> {
        match self.head()? {
            (4, _, n) => Ok(n as usize),
            (m, _, _) => Err(format!("cbor: an array expected, not major type {m}")),
        }
    }

    pub(crate) fn map(&mut self) -> Result<usize, String> {
        match self.head()? {
            (5, _, n) => Ok(n as usize),
            (m, _, _) => Err(format!("cbor: a dictionary expected, not major type {m}")),
        }
    }

    pub(crate) fn text(&mut self) -> Result<&'a str, String> {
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
    pub(crate) fn points(&mut self) -> Result<Vec<P>, String> {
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

pub(crate) fn field<'v>(map: &'v [(String, V)], key: &str) -> Result<&'v V, String> {
    map.iter()
        .find(|(k, _)| k == key)
        .map(|(_, v)| v)
        .ok_or(format!("config: no {key}"))
}

pub(crate) fn num(map: &[(String, V)], key: &str) -> Result<f64, String> {
    match field(map, key)? {
        V::Num(v) => Ok(*v),
        _ => Err(format!("config: {key} is no number")),
    }
}

pub(crate) fn flag(map: &[(String, V)], key: &str) -> Result<bool, String> {
    match field(map, key)? {
        V::Bool(v) => Ok(*v),
        _ => Err(format!("config: {key} is no boolean")),
    }
}

impl Reader<'_> {
    /// Numbers (x, dx, ...)
    pub(crate) fn nums(&mut self) -> Result<Vec<f64>, String> {
        let n = self.array()?;
        (0..n).map(|_| self.num()).collect()
    }

    /// Lines: points each
    pub(crate) fn lines(&mut self) -> Result<Vec<Vec<P>>, String> {
        let n = self.array()?;
        (0..n).map(|_| self.points()).collect()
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

    pub(crate) fn boolean(&mut self) -> Result<bool, String> {
        match self.value()? {
            V::Bool(b) => Ok(b),
            _ => Err("cbor: a boolean expected".into()),
        }
    }
}
