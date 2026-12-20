//! The map: its projection (plane-of's plane), its page (map-projection's px, py and frame), its
//! clip (map-clip's), as frame.typ gives them: a call is given what it needs, the rest left out
//! (`project` the projection alone; `paged` and `inside` its page too)

use std::ops::Deref;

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

/// The projection's plane (plane-of's): its kind, its constants
pub(crate) struct Projection {
    pub(crate) plane: Plane,
    pub(crate) sign: f64,
    pub(crate) s: f64,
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

pub(crate) struct Map {
    pub(crate) projection: Projection,
    pub(crate) curved: bool,
    pub(crate) pole: bool,
    // the page: a point's place (px, py; thinned), its cell
    pub(crate) k: f64,
    pub(crate) x0: f64,
    pub(crate) y0: f64,
    pub(crate) unit: f64,
    pub(crate) step: f64,
    // the frame (map-projection's inside: left, right, bottom, top), its middle and size
    pub(crate) left: f64,
    pub(crate) right: f64,
    pub(crate) bottom: f64,
    pub(crate) top: f64,
    pub(crate) cx: f64,
    pub(crate) cy: f64,
    pub(crate) w: f64,
    pub(crate) h: f64,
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
}

impl Deref for Map {
    type Target = Projection;

    fn deref(&self) -> &Projection {
        &self.projection
    }
}

/// What `spans` is, refused
const SPANS: &str = "config: spans is a list of numbers, each move a shape is seen at (0, a turn east, a turn west)";

fn has(m: &[(String, V)], key: &str) -> bool {
    m.iter().any(|(k, _)| k == key)
}

/// A number the call is not given (none of its business): 0
fn opt(m: &[(String, V)], key: &str) -> Result<f64, String> {
    if has(m, key) { num(m, key) } else { Ok(0.0) }
}

fn opt_flag(m: &[(String, V)], key: &str) -> Result<bool, String> {
    if has(m, key) { flag(m, key) } else { Ok(false) }
}

impl Projection {
    fn read(m: &[(String, V)]) -> Result<Self, String> {
        let V::Map(k) = field(m, "consts")?.clone() else {
            return Err("config: consts is a dictionary, the projection's constants".into());
        };
        let projection = match field(m, "projection")? {
            V::Text(t) => t.clone(),
            _ => return Err("config: projection is a name, a string".into()),
        };
        let plane = if !flag(m, "plane")? {
            Plane::Flat
        } else {
            match projection.as_str() {
                "equal-earth" => Plane::Earth,
                "albers" => Plane::Albers,
                "lambert" => Plane::Lambert,
                "azimuthal" => Plane::Polar,
                other => {
                    return Err(format!(
                        "config: no projection {other} on a plane (equal-earth, albers, lambert, azimuthal)"
                    ));
                }
            }
        };
        // (the atlas's units a degree: every side cut by it, a degree each, densified's)
        let s = num(m, "s")?;
        if !(s > 0.0 && s.is_finite()) {
            return Err(format!(
                "config: s is the atlas's units a degree, a number more than 0, not {s}"
            ));
        }
        Ok(Self {
            plane,
            sign: num(m, "sign")?,
            s,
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

impl Map {
    pub(crate) fn read(bytes: &[u8]) -> Result<Self, String> {
        let V::Map(m) = Reader::new(bytes).value()? else {
            return Err("config: a dictionary expected".into());
        };
        let spans = if !has(&m, "spans") {
            vec![0.0]
        } else {
            match field(&m, "spans")? {
                V::Arr(a) => a
                    .iter()
                    .map(|v| {
                        if let V::Num(x) = v {
                            Ok(*x)
                        } else {
                            Err(SPANS.to_string())
                        }
                    })
                    .collect::<Result<_, _>>()?,
                _ => return Err(SPANS.into()),
            }
        };
        let antipode = if !has(&m, "antipode") {
            None
        } else {
            match field(&m, "antipode")? {
                V::Null => None,
                V::Arr(a) => match a.as_slice() {
                    [V::Num(x), V::Num(y)] => Some((*x, *y)),
                    _ => return Err("config: antipode is (x, y) or none".into()),
                },
                _ => return Err("config: antipode is (x, y) or none".into()),
            }
        };
        Ok(Self {
            projection: Projection::read(&m)?,
            curved: opt_flag(&m, "curved")?,
            pole: opt_flag(&m, "pole")?,
            k: opt(&m, "k")?,
            x0: opt(&m, "x0")?,
            y0: opt(&m, "y0")?,
            unit: opt(&m, "unit")?,
            step: opt(&m, "step")?,
            left: opt(&m, "left")?,
            right: opt(&m, "right")?,
            bottom: opt(&m, "bottom")?,
            top: opt(&m, "top")?,
            cx: opt(&m, "cx")?,
            cy: opt(&m, "cy")?,
            w: opt(&m, "w")?,
            h: opt(&m, "h")?,
            fx0: opt(&m, "fx0")?,
            fx1: opt(&m, "fx1")?,
            fy0: opt(&m, "fy0")?,
            fy1: opt(&m, "fy1")?,
            spans,
            full: opt(&m, "full")?,
            edge: opt(&m, "edge")?,
            world_edge: opt_flag(&m, "world-edge")?,
            before_cell: opt(&m, "before-cell")?,
            antipode,
        })
    }

    /// A point of the plane on the page, raw (map-projection's px and py, the page's thinned's):
    /// a length per atlas unit `unit`, raw, the frame's top left (x0, y0)
    pub(crate) fn on_page(&self, (x, y): P) -> P {
        ((x * self.k - self.x0) * self.unit, (self.y0 - y) * self.unit)
    }
}
