//! The map: its projection, its page, its frame, as frame.typ's map-clip gives them

use crate::P;
use crate::cbor::{Reader, V, field, flag, num};

#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Plane {
    Flat,
    Earth,
    Albers,
    Lambert,
    Polar,
}

pub(crate) struct Map {
    pub(crate) plane: Plane,
    pub(crate) curved: bool,
    pub(crate) pole: bool,
    pub(crate) sign: f64,
    pub(crate) s: f64,
    // the page: a point's place (thinned), its cell
    pub(crate) k: f64,
    pub(crate) x0: f64,
    pub(crate) y0: f64,
    pub(crate) unit: f64,
    pub(crate) step: f64,
    // the frame, a little beyond
    pub(crate) fx0: f64,
    pub(crate) fx1: f64,
    pub(crate) fy0: f64,
    pub(crate) fy1: f64,
    pub(crate) spans: Vec<f64>,
    pub(crate) full: f64,
    pub(crate) edge: f64,
    pub(crate) world_edge: bool,
    pub(crate) before_cell: f64,
    pub(crate) antipode: Option<P>,
    // the projection's constants
    pub(crate) rad: f64,
    pub(crate) deg: f64,
    pub(crate) big: f64,
    pub(crate) n: f64,
    pub(crate) c: f64,
    pub(crate) r0: f64,
    pub(crate) middle: f64,
    pub(crate) lon0: f64,
    pub(crate) sin1: f64,
    pub(crate) cos1: f64,
    pub(crate) a: [f64; 4],
    pub(crate) mm: f64,
}

impl Map {
    pub(crate) fn read(bytes: &[u8]) -> Result<Self, String> {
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
}
