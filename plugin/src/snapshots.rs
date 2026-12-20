//! Snapshots of the calls' whole answers: every function Typst calls (lib.rs's), called as Typst
//! calls it, its arguments as CBOR, on maps as Typst makes them, each answer's every byte pinned
//! (its length and hash in `fixtures/answers.txt`).
//!
//! Their maps (`fixtures/<map>/`), each a few of the arguments Typst gave the plugin for a map
//! (Typst 0.15.1, the packages' own calls caught on their way to the plugin), cut to a few of their
//! items (their bytes as Typst encoded them), and its settings: `config.cbor` map-clip's (its
//! projection, its page and its clip: plugin.typ's `clip-config`), `page.cbor` map-projection's
//! (its projection and its page: `page-config`, `paged`'s and `inside`'s), `plane.cbor` its
//! projection alone (`projection-config`, `project`'s): one map's settings, the numbers Typst gave
//! (their levels written since in CBOR's canonical form, the same numbers to the bit). `fiji`
//! (`frame: "Fiji"`: equirectangular across the 180th meridian, its copies a turn
//! east and west), `ee` (Equal Earth, the world centred on the Pacific, its edge at the 180th
//! meridian: Antarctica's seams, a ring wrapped round it, a name's spots), `europe` (Albers:
//! `frame: "Europe"`, cities, rivers, a route by sea), `asia` (Lambert: `frame: "Asia"`, its
//! antipode), `arctic` (centred on the north pole: Greenland, Iceland, Norway, a route), `polar`
//! (on the south pole: `frame: "Antarctica"`), `brittany` (equirectangular: `frame: ("France",
//! "Bretagne")`, the elevation's tints). `atlas`: what no map's config shapes (points on land,
//! rings from arcs, a name's nearest).
//!
//! Each map's calls are those Typst made, and others built on its rings: their points as lines,
//! places, shapes, ways and spots, a third and a tenth of a unit off too (the atlas's whole
//! units otherwise), so that every function runs on every map.
//!
//! A snapshot failing means a call's answer changed: its arithmetic or its writing. The maps'
//! SVG compared before and after first (CONTRIBUTING.md, The geometry plugin); taken only when
//! they are the same: `UPDATE_SNAPSHOTS=1 cargo test snapshots` writes the answers' file anew.
//! The answers now are in `target/answer-snapshots/`, to compare.

use std::fmt::Write as _;
use std::path::PathBuf;

use crate::P;
use crate::map::{Clip, Map, Plane};
use crate::rings::Item;
use crate::testing::{C, cbor_points};

fn fixtures() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("src/fixtures")
}

fn fixture(name: &str) -> Option<Vec<u8>> {
    std::fs::read(fixtures().join(name)).ok()
}

fn needed(name: &str) -> Vec<u8> {
    fixture(name).unwrap_or_else(|| panic!("no fixture {name}"))
}

/// FNV-1a, 64 bits: an answer's fingerprint
fn hash(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf2_9ce4_8422_2325, |h, &b| {
        (h ^ b as u64).wrapping_mul(0x0100_0000_01b3)
    })
}

/// Points a third of a unit east and a tenth south (the atlas's are whole units)
fn off(points: &[P]) -> Vec<P> {
    points.iter().map(|&(x, y)| (x + 1.0 / 3.0, y - 0.1)).collect()
}

fn lines_c(lines: &[Vec<P>]) -> C {
    C::A(lines.iter().map(|l| cbor_points(l)).collect())
}

fn bounds_c(b: Option<[f64; 4]>) -> C {
    match b {
        Some(b) => C::A(b.iter().map(|&v| C::F(v)).collect()),
        None => C::Null,
    }
}

/// The answers of a map's calls, each named `<map>/<call>`
fn map_answers(name: &str, out: &mut Vec<(String, Vec<u8>)>) {
    let config = needed(&format!("{name}/config.cbor"));
    let page = needed(&format!("{name}/page.cbor"));
    let plane = needed(&format!("{name}/plane.cbor"));
    let rings = needed(&format!("{name}/rings.cbor"));
    let map = Map::<Clip>::read(&config).unwrap();
    let mut add = |call: &str, answer: Result<Vec<u8>, String>| {
        let answer = answer.unwrap_or_else(|e| panic!("{name}/{call}: refused: {e}"));
        out.push((format!("{name}/{call}"), answer));
    };
    add("rings", crate::rings(&config, &rings));
    for call in ["lines", "places", "ways", "paged", "inside", "project", "shapes"] {
        if let Some(items) = fixture(&format!("{name}/{call}.cbor")) {
            let answer = match call {
                "lines" => crate::lines(&config, &items),
                "places" => crate::places(&config, &items),
                "ways" => crate::ways(&config, &items),
                "paged" => crate::paged(&page, &items),
                "inside" => crate::inside(&page, &items),
                "project" => crate::project(&plane, &items),
                _ => crate::shapes(&config, &items),
            };
            add(&format!("{call} (Typst's)"), answer);
        }
    }
    if let (Some(land), Some(spots)) = (
        fixture(&format!("{name}/land.cbor")),
        fixture(&format!("{name}/spots.cbor")),
    ) {
        add("spots_on_land (Typst's)", crate::spots_on_land(&config, &land, &spots));
    }

    // (calls built on its rings: a few of them, as lines, their points a third of a unit off too)
    let items = Item::read_all(&rings).unwrap();
    // (four of them drawn (two at least), of 8 to 400 points)
    let drawn = |i: &Item| {
        let one = C::A(vec![C::M(vec![("p", cbor_points(&i.points)), ("b", bounds_c(i.b))])]);
        crate::rings(&config, &one.bytes()).unwrap().contains(&b'*')
    };
    let chosen: Vec<&Item> = items
        .iter()
        .filter(|i| (8..=400).contains(&i.points.len()) && drawn(i))
        .take(4)
        .collect();
    assert!(chosen.len() >= 2, "{name}: two rings drawn at least");
    let mut lines: Vec<Vec<P>> = chosen.iter().map(|i| i.points.clone()).collect();
    lines.extend(chosen.iter().map(|i| off(&i.points)));
    let points: Vec<P> = lines.iter().flatten().copied().collect();
    let some: Vec<P> = points.iter().step_by(7).copied().collect();
    let full = map.clip.full;

    let groups = C::A(
        ["runs", "cut", "flat"]
            .iter()
            .map(|&k| C::M(vec![("kind", C::T(k)), ("l", lines_c(&lines))]))
            .collect(),
    );
    add("lines", crate::lines(&config, &groups.bytes()));
    let places = C::A(vec![
        C::M(vec![("at", cbor_points(&some))]),
        C::M(vec![("at", cbor_points(&off(&some)))]),
        C::M(vec![("l", lines_c(&lines))]),
        C::M(vec![("l", lines_c(&lines[..1]))]),
    ]);
    add("places", crate::places(&config, &places.bytes()));
    let ways = C::A(
        lines
            .iter()
            .flat_map(|l| [0.0, full, -full].map(|d| C::M(vec![("p", cbor_points(l)), ("shift", C::F(d))])))
            .collect(),
    );
    add("ways", crate::ways(&config, &ways.bytes()));
    let paged = C::A(
        lines
            .iter()
            .flat_map(|l| {
                [C::Null, C::T("ring"), C::T("line")].map(|d| C::M(vec![("p", cbor_points(l)), ("densify", d)]))
            })
            .collect(),
    );
    add("paged", crate::paged(&page, &paged.bytes()));
    add("inside", crate::inside(&page, &cbor_points(&points).bytes()));
    add("project", crate::project(&plane, &cbor_points(&points).bytes()));
    let shapes = C::A(
        chosen
            .iter()
            .zip(chosen.iter().rev())
            .flat_map(|(a, b)| {
                [
                    C::M(vec![
                        ("b", bounds_c(a.b)),
                        ("r", lines_c(std::slice::from_ref(&a.points))),
                    ]),
                    C::M(vec![
                        ("b", C::Null),
                        ("r", lines_c(&[a.points.clone(), off(&b.points)])),
                    ]),
                ]
            })
            .collect(),
    );
    add("shapes", crate::shapes(&config, &shapes.bytes()));
    // (rings round its rings' middle, from a few degrees wide to most of a hemisphere: across the
    // frame's sides, cut there, and across the 180th meridian; drawn, as shapes, as lines)
    let (mx, my) = points.iter().fold((0.0, 0.0), |(x, y), q| (x + q.0, y + q.1));
    let (mx, my) = (mx / points.len() as f64, my / points.len() as f64);
    let around: Vec<Vec<P>> = [2.7, 9.3, 23.9, 61.7]
        .iter()
        .map(|r| {
            (0..37)
                .map(|j| {
                    let t = j as f64 * 2.0 * std::f64::consts::PI / 37.0 + 0.3;
                    let (x, y) = (
                        mx + r * map.projection.s * libm::cos(t),
                        my + r * map.projection.s * 0.7 * libm::sin(t),
                    );
                    (x, y.clamp(-89.9 * map.projection.s, 89.9 * map.projection.s))
                })
                .collect()
        })
        .collect();
    let rings_around = C::A(
        around
            .iter()
            .map(|r| C::M(vec![("p", cbor_points(r)), ("b", C::Null), ("l", C::F(127.0))]))
            .collect(),
    );
    add("rings (around)", crate::rings(&config, &rings_around.bytes()));
    let shapes_around = C::A(vec![
        C::M(vec![("b", C::Null), ("r", lines_c(&around[2..]))]),
        C::M(vec![("b", C::Null), ("r", lines_c(&around[1..2]))]),
    ]);
    add("shapes (around)", crate::shapes(&config, &shapes_around.bytes()));
    let lines_around = C::A(vec![
        C::M(vec![("kind", C::T("runs")), ("l", lines_c(&around))]),
        C::M(vec![("kind", C::T("cut")), ("l", lines_c(&around))]),
    ]);
    add("lines (around)", crate::lines(&config, &lines_around.bytes()));
    add("sizes", crate::sizes(&lines_c(&lines).bytes()));
    // (its rings' points and their sides' middles, a little off, within them or not)
    let near: Vec<P> = lines
        .iter()
        .flat_map(|l| {
            l.windows(2)
                .map(|w| ((w[0].0 + w[1].0) / 2.0 + 0.37, (w[0].1 + w[1].1) / 2.0 - 0.29))
        })
        .collect();
    add(
        "on_land",
        crate::on_land(&lines_c(&lines).bytes(), &cbor_points(&near).bytes()),
    );
    // (a name's spots on its rings: on each's box on the page, a grid of them, the name a quarter
    // of it wide, a fifth of it high)
    let (mut w, mut h, mut at) = (0.0, 0.0, Vec::new());
    for ring in &lines[..chosen.len()] {
        let page = map.shape_page(ring).unwrap();
        let (mut x0, mut x1, mut y0, mut y1) = (f64::INFINITY, f64::NEG_INFINITY, f64::INFINITY, f64::NEG_INFINITY);
        for &(x, y) in &page {
            (x0, x1, y0, y1) = (x0.min(x), x1.max(x), y0.min(y), y1.max(y));
        }
        (w, h) = ((x1 - x0) / 4.1, (y1 - y0) / 5.3);
        for i in 0..4 {
            for j in 0..4 {
                at.push((x0 + (x1 - x0) * i as f64 / 4.3, y0 + (y1 - y0) * j as f64 / 4.7));
            }
        }
    }
    let spots = C::M(vec![("w", C::F(w)), ("h", C::F(h)), ("at", cbor_points(&at))]);
    // (its land: on a polar plane, as drawn: its points on the plane)
    let land: Vec<Vec<P>> = if map.projection.plane == Plane::Polar {
        lines.iter().map(|l| map.projection.flats(l)).collect()
    } else {
        lines.clone()
    };
    add(
        "spots_on_land",
        crate::spots_on_land(&config, &lines_c(&land).bytes(), &spots.bytes()),
    );
}

/// Every answer, named
fn answers() -> Vec<(String, Vec<u8>)> {
    let mut out = Vec::new();
    for name in ["fiji", "ee", "europe", "asia", "arctic", "polar", "brittany"] {
        map_answers(name, &mut out);
    }
    let atlas = |call: &str, answer: Result<Vec<u8>, String>| {
        (
            format!("atlas/{call}"),
            answer.unwrap_or_else(|e| panic!("atlas/{call}: refused: {e}")),
        )
    };
    out.push(atlas(
        "on_land",
        crate::on_land(&needed("atlas/land.cbor"), &needed("atlas/points.cbor")),
    ));
    out.push(atlas(
        "arced",
        crate::arced(&needed("atlas/arcs.cbor"), &needed("atlas/arced.cbor")),
    ));
    out.push(atlas(
        "arced (backwards)",
        crate::arced(
            &needed("atlas/arcs-backwards.cbor"),
            &needed("atlas/arced-backwards.cbor"),
        ),
    ));
    let names = needed("atlas/names.cbor");
    out.push(atlas("nearest", crate::nearest(&needed("atlas/key.cbor"), &names)));
    // (names of its own written otherwise: a letter left out or another, one accented, its words
    // in another order)
    for key in ["misisippi", "river tames", "tarń", "aldan river", "fitzroi"] {
        out.push(atlas(
            &format!("nearest '{key}'"),
            crate::nearest(key.as_bytes(), &names),
        ));
    }
    out
}

/// The answers' file: a line an answer, `<its length> <its hash> <its name>`
fn listed(answers: &[(String, Vec<u8>)]) -> String {
    let mut out = String::new();
    for (name, answer) in answers {
        let _ = writeln!(out, "{} {:016x} {name}", answer.len(), hash(answer));
    }
    out
}

#[test]
fn snapshots() {
    let answers = answers();
    let now = listed(&answers);
    let file = fixtures().join("answers.txt");
    if std::env::var_os("UPDATE_SNAPSHOTS").is_some() {
        std::fs::write(&file, &now).unwrap();
        eprintln!(
            "UPDATE_SNAPSHOTS: {} written anew. Commit it only when the maps' SVG are the same before and after \
             (CONTRIBUTING.md, The geometry plugin)",
            file.display()
        );
        return;
    }
    let before = std::fs::read_to_string(&file).unwrap_or_default();
    if now == before {
        return;
    }
    // (the answers now, to compare)
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("target/answer-snapshots");
    let _ = std::fs::create_dir_all(&dir);
    for (name, answer) in &answers {
        let _ = std::fs::write(dir.join(name.replace(['/', ' ', '(', ')', '\''], "_")), answer);
    }
    let before: Vec<&str> = before.lines().collect();
    let changed: Vec<&str> = now.lines().filter(|l| !before.contains(l)).collect();
    let gone: Vec<&str> = before
        .iter()
        .copied()
        .filter(|l| !now.lines().any(|n| n == *l))
        .collect();
    panic!(
        "the answers changed (length, hash, call):\n  now:    {}\n  before: {}\nCompare the maps' SVG before and after \
         (CONTRIBUTING.md, The geometry plugin); only when they are the same: UPDATE_SNAPSHOTS=1 cargo test \
         snapshots. The answers now are in {}",
        changed.join("\n          "),
        gone.join("\n          "),
        dir.display()
    );
}
