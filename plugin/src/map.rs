//! The map: its projection (plane-of's constants), its page (map-projection's px, py and frame),
//! its clip (map-clip's), as frame.typ gives them: a call is given what it needs, the rest left out
//! (`project` the projection alone; `paged` and `inside` its page too)

use std::ops::Deref;

use crate::P;
use crate::cbor::{Dict, Reader, V};

#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Plane {
    Flat,
    Earth,
    Albers,
    Lambert,
    Polar,
}

/// The projection's plane (map-projection's `projected`, plane-of's constants): its kind, its
/// constants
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
    // the frame (map-projection's: left, right, bottom, top), its middle and size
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

impl Projection {
    fn read(m: &Dict) -> Result<Self, String> {
        let V::Map(k) = m.field("consts")? else {
            return Err("config: consts is a dictionary, the projection's constants".into());
        };
        let k = Dict(k);
        let projection = match m.field("projection")? {
            V::Text(t) => t,
            _ => return Err("config: projection is a name, a string".into()),
        };
        let plane = if !m.flag("plane")? {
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
        // (the atlas's units a degree: every side cut by it, a degree each, `densified`'s)
        let s = m.num("s")?;
        if !(s > 0.0 && s.is_finite()) {
            return Err(format!(
                "config: s is the atlas's units a degree, a number more than 0, not {s}"
            ));
        }
        Ok(Self {
            plane,
            sign: m.num("sign")?,
            s,
            rad: k.num("rad")?,
            deg: k.num("deg")?,
            big: k.num("big")?,
            n: k.num("n")?,
            c: k.num("c")?,
            r0: k.num("r0")?,
            middle: k.num("middle")?,
            lon0: k.num("lon0")?,
            sin1: k.num("sin1")?,
            cos1: k.num("cos1")?,
            a: [k.num("a1")?, k.num("a2")?, k.num("a3")?, k.num("a4")?],
            mm: k.num("mm")?,
        })
    }
}

impl Map {
    pub(crate) fn read(bytes: &[u8]) -> Result<Self, String> {
        let V::Map(m) = Reader::new(bytes).value()? else {
            return Err("config: a dictionary expected".into());
        };
        let m = Dict(&m);
        let spans = match m.get("spans") {
            None => vec![0.0],
            Some(V::Arr(a)) => a
                .iter()
                .map(|v| {
                    if let V::Num(x) = v {
                        Ok(*x)
                    } else {
                        Err(SPANS.to_string())
                    }
                })
                .collect::<Result<_, _>>()?,
            Some(_) => return Err(SPANS.into()),
        };
        let antipode = match m.get("antipode") {
            None | Some(V::Null) => None,
            Some(V::Arr(a)) if let [V::Num(x), V::Num(y)] = a.as_slice() => Some((*x, *y)),
            Some(_) => return Err("config: antipode is (x, y) or none".into()),
        };
        Ok(Self {
            projection: Projection::read(&m)?,
            curved: m.flag_or_false("curved")?,
            pole: m.flag_or_false("pole")?,
            k: m.num_or_0("k")?,
            x0: m.num_or_0("x0")?,
            y0: m.num_or_0("y0")?,
            unit: m.num_or_0("unit")?,
            step: m.num_or_0("step")?,
            left: m.num_or_0("left")?,
            right: m.num_or_0("right")?,
            bottom: m.num_or_0("bottom")?,
            top: m.num_or_0("top")?,
            cx: m.num_or_0("cx")?,
            cy: m.num_or_0("cy")?,
            w: m.num_or_0("w")?,
            h: m.num_or_0("h")?,
            fx0: m.num_or_0("fx0")?,
            fx1: m.num_or_0("fx1")?,
            fy0: m.num_or_0("fy0")?,
            fy1: m.num_or_0("fy1")?,
            spans,
            full: m.num_or_0("full")?,
            edge: m.num_or_0("edge")?,
            world_edge: m.flag_or_false("world-edge")?,
            before_cell: m.num_or_0("before-cell")?,
            antipode,
        })
    }

    /// A point of the plane on the page, raw (map-projection's px and py, `thinned`'s):
    /// a length per atlas unit `unit`, raw, the frame's top left (x0, y0)
    pub(crate) fn on_page(&self, (x, y): P) -> P {
        ((x * self.k - self.x0) * self.unit, (self.y0 - y) * self.unit)
    }

    /// A point of the page (raw) back on the atlas, `on_page`'s inverse: on a curved plane through
    /// its own (`unflat`)
    pub(crate) fn back(&self, (qx, qy): P) -> P {
        let (u, v) = (
            qx / self.unit + self.cx - self.w / 2.0,
            self.cy + self.h / 2.0 - qy / self.unit,
        );
        if self.curved {
            self.unflat((u, v))
        } else {
            (u / self.k, v)
        }
    }

    /// A point within the frame, a little beyond (`runs`')
    pub(crate) fn wide(&self, (x, y): P) -> bool {
        x >= self.fx0 && x <= self.fx1 && y >= self.fy0 && y <= self.fy1
    }

    /// A box (x0, y0, x1, y1) meeting the frame, a little beyond
    pub(crate) fn meets(&self, b: [f64; 4]) -> bool {
        b[2] >= self.fx0 && b[0] <= self.fx1 && b[3] >= self.fy0 && b[1] <= self.fy1
    }

    /// A box (x0, y0, x1, y1) within the frame, a little beyond
    pub(crate) fn holds(&self, b: [f64; 4]) -> bool {
        b[0] >= self.fx0 && b[2] <= self.fx1 && b[1] >= self.fy0 && b[3] <= self.fy1
    }
}
