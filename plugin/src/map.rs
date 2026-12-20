//! The map's settings, as plugin.typ's builders make them (`projection-config`, `page-config`,
//! `clip-config`), each level read strictly (`Settings`): a call reads the levels it needs, each
//! whole, and nothing else (`project` the projection; `paged` and `inside` the page too; the
//! rest the clip too)

use crate::P;
use crate::cbor::{Reader, Settings, V};

#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Plane {
    Flat,
    Earth,
    Albers,
    Lambert,
    Polar,
}

/// The projections Typst picks (frame.typ's pick-projection), each its plane
pub(crate) const PLANES: [(&str, Plane); 5] = [
    ("equirectangular", Plane::Flat),
    ("equal-earth", Plane::Earth),
    ("albers", Plane::Albers),
    ("lambert", Plane::Lambert),
    ("azimuthal", Plane::Polar),
];

/// The projection (`projection-config`: map-projection's, plane-of's constants): its plane (its
/// name), the pole's sign on a polar plane, the atlas's units a degree, its constants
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

/// The page (`page-config`: map-projection's): a point's place on it (px, py: `x-scale` the
/// longitudes' on an equirectangular page, 1 on a plane; the frame's top left x0, y0; `unit` a
/// length per atlas unit, raw), the frame (left, right, bottom, top), its middle and size, and the
/// turns a shape is seen at (`spans`: 0, a turn east, a turn west; on a plane 0 alone)
pub(crate) struct Page {
    pub(crate) x_scale: f64,
    pub(crate) x0: f64,
    pub(crate) y0: f64,
    pub(crate) unit: f64,
    pub(crate) left: f64,
    pub(crate) right: f64,
    pub(crate) bottom: f64,
    pub(crate) top: f64,
    pub(crate) cx: f64,
    pub(crate) cy: f64,
    pub(crate) w: f64,
    pub(crate) h: f64,
    pub(crate) spans: Vec<f64>,
}

/// The clip (`clip-config`: map-clip's): the page's cell (`step`, points), the frame a little
/// beyond (fx0, fx1, fy0, fy1), the world's width and its edge (`full`, `edge`: Equal Earth's
/// `world-edge`, its rings cut there), the atlas's grid a curved plane thins on first
/// (`before-cell`), Lambert's point opposite its middle (`antipode`, or none), the plane curved
/// (Equal Earth, Albers, Lambert: a point back through `unflat`), centred on a pole
pub(crate) struct Clip {
    pub(crate) step: f64,
    pub(crate) fx0: f64,
    pub(crate) fx1: f64,
    pub(crate) fy0: f64,
    pub(crate) fy1: f64,
    pub(crate) full: f64,
    pub(crate) edge: f64,
    pub(crate) world_edge: bool,
    pub(crate) before_cell: f64,
    pub(crate) antipode: Option<P>,
    pub(crate) curved: bool,
    pub(crate) pole: bool,
}

/// The map, a call's levels: its projection, its page and its clip (`Map<()>`, a page's calls':
/// `paged`, `inside`, given no clip)
pub(crate) struct Map<C = Clip> {
    pub(crate) projection: Projection,
    pub(crate) page: Page,
    pub(crate) clip: C,
}

/// A config's top level, read whole
fn top(bytes: &[u8]) -> Result<V, String> {
    Reader::new(bytes).value()
}

impl Projection {
    /// A config of the projection alone (`project`'s)
    pub(crate) fn read(bytes: &[u8]) -> Result<Self, String> {
        let value = top(bytes)?;
        let mut config = Settings::new("config".into(), &value)?;
        let projection = Self::of(config.level("projection")?)?;
        config.end()?;
        Ok(projection)
    }

    fn of(mut p: Settings) -> Result<Self, String> {
        let name = match p.field("name")? {
            V::Text(t) => t,
            _ => return Err(p.wrong("name is a projection's name, a string")),
        };
        let Some(&(_, plane)) = PLANES.iter().find(|(n, _)| n == name) else {
            let names: Vec<&str> = PLANES.iter().map(|(n, _)| *n).collect();
            return Err(p.wrong(&format!("no projection {name} ({})", names.join(", "))));
        };
        // (the atlas's units a degree: every side cut by it, a degree each, `densified`'s)
        let s = p.num("s")?;
        if !(s > 0.0 && s.is_finite()) {
            return Err(p.wrong(&format!(
                "s is the atlas's units a degree, a number more than 0, not {s}"
            )));
        }
        let projection = Self {
            plane,
            sign: p.num("sign")?,
            s,
            rad: p.num("rad")?,
            deg: p.num("deg")?,
            big: p.num("big")?,
            n: p.num("n")?,
            c: p.num("c")?,
            r0: p.num("r0")?,
            middle: p.num("middle")?,
            lon0: p.num("lon0")?,
            sin1: p.num("sin1")?,
            cos1: p.num("cos1")?,
            a: [p.num("a1")?, p.num("a2")?, p.num("a3")?, p.num("a4")?],
            mm: p.num("mm")?,
        };
        p.end()?;
        Ok(projection)
    }
}

impl Page {
    fn of(mut p: Settings) -> Result<Self, String> {
        let spans = match p.field("spans")? {
            V::Arr(a) if !a.is_empty() => a
                .iter()
                .map(|v| if let V::Num(x) = v { Some(*x) } else { None })
                .collect::<Option<_>>(),
            _ => None,
        }
        .ok_or_else(|| {
            p.wrong("spans is a list of numbers, each move a shape is seen at (0, a turn east, a turn west)")
        })?;
        let page = Self {
            x_scale: p.num("x-scale")?,
            x0: p.num("x0")?,
            y0: p.num("y0")?,
            unit: p.num("unit")?,
            left: p.num("left")?,
            right: p.num("right")?,
            bottom: p.num("bottom")?,
            top: p.num("top")?,
            cx: p.num("cx")?,
            cy: p.num("cy")?,
            w: p.num("w")?,
            h: p.num("h")?,
            spans,
        };
        p.end()?;
        Ok(page)
    }
}

impl Clip {
    fn of(mut c: Settings) -> Result<Self, String> {
        let antipode = match c.field("antipode")? {
            V::Null => None,
            V::Arr(a) if let [V::Num(x), V::Num(y)] = a.as_slice() => Some((*x, *y)),
            _ => return Err(c.wrong("antipode is (x, y) or none")),
        };
        let clip = Self {
            step: c.num("step")?,
            fx0: c.num("fx0")?,
            fx1: c.num("fx1")?,
            fy0: c.num("fy0")?,
            fy1: c.num("fy1")?,
            full: c.num("full")?,
            edge: c.num("edge")?,
            world_edge: c.flag("world-edge")?,
            before_cell: c.num("before-cell")?,
            antipode,
            curved: c.flag("curved")?,
            pole: c.flag("pole")?,
        };
        c.end()?;
        Ok(clip)
    }
}

/// A map's levels after its page: none (`Map<()>`), or its clip
pub(crate) trait Level: Sized {
    fn of(config: &mut Settings) -> Result<Self, String>;
}

impl Level for () {
    fn of(_: &mut Settings) -> Result<Self, String> {
        Ok(())
    }
}

impl Level for Clip {
    fn of(config: &mut Settings) -> Result<Self, String> {
        Clip::of(config.level("clip")?)
    }
}

impl<C: Level> Map<C> {
    /// A config of the projection, the page and (`Map<Clip>`) the clip, each level whole, nothing
    /// else
    pub(crate) fn read(bytes: &[u8]) -> Result<Self, String> {
        let value = top(bytes)?;
        let mut config = Settings::new("config".into(), &value)?;
        let map = Self {
            projection: Projection::of(config.level("projection")?)?,
            page: Page::of(config.level("page")?)?,
            clip: C::of(&mut config)?,
        };
        config.end()?;
        Ok(map)
    }
}

impl<C> Map<C> {
    /// A point of the plane on the page, raw (map-projection's px and py, `thinned`'s):
    /// a length per atlas unit `unit`, raw, the frame's top left (x0, y0)
    pub(crate) fn on_page(&self, (x, y): P) -> P {
        let page = &self.page;
        ((x * page.x_scale - page.x0) * page.unit, (page.y0 - y) * page.unit)
    }
}

impl Map {
    /// A point of the page (raw) back on the atlas, `on_page`'s inverse: on a curved plane through
    /// its own (`unflat`)
    pub(crate) fn back(&self, (qx, qy): P) -> P {
        let page = &self.page;
        let (u, v) = (
            qx / page.unit + page.cx - page.w / 2.0,
            page.cy + page.h / 2.0 - qy / page.unit,
        );
        if self.clip.curved {
            self.projection.unflat((u, v))
        } else {
            (u / page.x_scale, v)
        }
    }

    /// A point within the frame, a little beyond (`runs`')
    pub(crate) fn wide(&self, (x, y): P) -> bool {
        let c = &self.clip;
        x >= c.fx0 && x <= c.fx1 && y >= c.fy0 && y <= c.fy1
    }

    /// A box (x0, y0, x1, y1) meeting the frame, a little beyond
    pub(crate) fn meets(&self, b: [f64; 4]) -> bool {
        let c = &self.clip;
        b[2] >= c.fx0 && b[0] <= c.fx1 && b[3] >= c.fy0 && b[1] <= c.fy1
    }

    /// A box (x0, y0, x1, y1) within the frame, a little beyond
    pub(crate) fn holds(&self, b: [f64; 4]) -> bool {
        let c = &self.clip;
        b[0] >= c.fx0 && b[2] <= c.fx1 && b[1] >= c.fy0 && b[3] <= c.fy1
    }
}
