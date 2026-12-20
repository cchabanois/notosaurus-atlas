//! The drawing's arithmetic to the bit on numbers of no exact binary form (a tenth, a third, a
//! root): the atlas's whole units and the tests' round numbers leave an order of operations
//! unseen (`a * b / c` and `a / c * b` the same on them), these do not. And the ties, each
//! decided as Typst decides it: a point on a cell's edge, two places as near, a ring as large as
//! the least drawn, a shape's middle half a turn from the frame's.

use std::f64::consts::{E, PI, SQRT_2};

use crate::P;
use crate::clip::cut;
use crate::map::Map;
use crate::testing::{C, cbor_points, check_bits, coords, flat_map};

/// A pentagon of no exact binary coordinates, across 0 both ways
const PENTAGON: [P; 5] = [
    (0.1, 1.0 / 3.0),
    (3.0 * SQRT_2, E),
    (PI, -2.0 / 7.0),
    (-1.7320508075688772, 1.0 / 9.0),
    (-4.4, 17.29 / 3.0),
];

/// A flat map on a page of no round numbers (fiji's: its scale, its unit, its frame's corner)
fn page_map() -> Map {
    let mut m = flat_map();
    (m.page.x_scale, m.page.x0, m.page.y0, m.page.unit, m.clip.step) =
        (0.9528999744119667, 16862.232077201836, -1584.9, 69.76744186046511, 1.0);
    m
}

/// `cut`'s crossings, `y + dy * (bound - x) / dx` in that order: on each side of each bound, each
/// axis (the bounds those where another order rounds otherwise)
#[test]
fn cut_bits() {
    let mut got = Vec::new();
    for (axis, bound) in [(0, 1.0 / 7.0), (0, 0.9), (0, -1.0 / 3.0), (1, 0.7), (1, 0.9), (1, 1.1)] {
        for low in [true, false] {
            got.extend(coords(&cut(&PENTAGON, axis, bound, low)));
        }
    }
    check_bits("cut", &got, &CUT);
}

/// `densified`'s points, `a + d * j / n` in that order, a ring's and a line's
#[test]
fn densified_bits() {
    let m = flat_map();
    let points: Vec<P> = PENTAGON.iter().map(|&(x, y)| (x * 271.3, y * 97.1)).collect();
    let mut got = coords(&m.projection.densified(&points, true).unwrap());
    got.extend(coords(&m.projection.densified(&points[1..4], false).unwrap()));
    check_bits("densified", &got, &DENSIFIED);
}

/// `thinned`'s points on the page, `(x * k - x0) * unit`, a cell a point (a raw length divided
/// by 127, as Typst divides it)
#[test]
fn thinned_bits() {
    let m = page_map();
    let points: Vec<P> = (0..40)
        .map(|i| {
            let t = i as f64 * 0.37 + 0.1;
            (17695.7 + 30.0 * libm::cos(t) * t, -1765.5 + 21.0 * libm::sin(t) / 3.0)
        })
        .collect();
    check_bits("thinned", &coords(&m.thinned(&points)), &THINNED);
}

/// A point on a cell's edge, its length in points a raw length divided by 127 (as Typst divides
/// it, `x / 1pt`): in the cell it begins (1828.8 / 127 / 1.6 is 9; times 1 / 127, under 9),
/// with the point before it in that cell, the one kept (the least x)
#[test]
fn thinned_cell_edge() {
    let mut m = flat_map();
    (m.page.x_scale, m.page.x0, m.page.y0, m.page.unit, m.clip.step) = (1.0, 0.0, 0.0, 1.0, 1.6);
    let a = (127.0 * 1.6 * 9.5, -100.0);
    let b = (1828.8, -100.0);
    assert_eq!(m.thinned(&[a, b]), [(1828.8, 100.0)]);
}

/// A ring point on a cell's edge of the atlas's grid (`shape_paths`' `grid_thinned`, `x / cell`):
/// in the cell it ends (3540.548333333333 / 1.8203333333333334 is 1944.99...; times its inverse,
/// 1945), left out after a point of that cell
#[test]
fn gridded_cell_edge() {
    let mut m = flat_map();
    (m.page.x_scale, m.page.x0, m.page.y0, m.page.unit, m.clip.step) = (1.0, 0.0, 0.0, 1000.0, 1.0);
    (m.clip.fx0, m.clip.fx1, m.clip.fy0, m.clip.fy1) = (-1e6, 1e6, -1e6, 1e6);
    m.clip.before_cell = 0.9101666666666667;
    let cell = 2.0 * m.clip.before_cell;
    let ring = [
        (1944.5 * cell, 0.5 * cell),
        (3540.548333333333, 0.5 * cell),
        (1944.5 * cell, 5.5 * cell),
        (1940.5 * cell, 3.5 * cell),
    ];
    let copies = m.shape_paths(&[ring.to_vec()], None).unwrap();
    assert_eq!(copies.len(), 1);
    assert_eq!(copies[0][0].len(), 3, "{:?}", copies[0][0]);
}

/// Two places as near the frame's middle: the first (Typst's sort keeps their order)
#[test]
fn place_of_tie() {
    let mut m = page_map();
    (m.page.left, m.page.right, m.page.bottom, m.page.top) = (17695.699999999997, 18047.3, -1946.1, -1584.9);
    (m.page.cx, m.page.cy, m.page.w, m.page.h) = (17029.75189270346, -1765.5, 335.0396310032505, 361.2);
    m.page.spans = vec![0.0, 36000.0, -36000.0];
    let (above, below) = ((17800.1, -1765.0), (17800.1, -1766.0));
    assert_eq!(m.place_of(&[above, below]), Some(above));
    assert_eq!(m.place_of(&[below, above]), Some(below));
}

/// A shape's middle (lo + hi) / 2, as Typst works it out: here half a turn from the frame's
/// middle either way, the first turn of the nearest kept (its points as they are; as
/// lo + (hi - lo) / 2, a turn west)
#[test]
fn shape_page_half_a_turn() {
    let mut m = flat_map();
    (m.page.x_scale, m.page.x0, m.page.y0, m.page.unit) = (1.0, 0.0, 0.0, 1.0);
    (m.page.left, m.page.right) = (-18260.7, -17660.7);
    m.page.spans = vec![0.0, 36000.0, -36000.0];
    let shape = [(-24.06, 1.0 / 3.0), (102.65999999999853, 0.1)];
    let paged = m.shape_page(&shape).unwrap();
    assert_eq!(paged, [(-24.06, -1.0 / 3.0), (102.65999999999853, -0.1)]);
}

/// A ring drawn from the least it is drawn from (`l`): its box on the page as wide as it, drawn;
/// a hair wider than it, not
#[test]
fn rings_least_drawn() {
    let config = std::fs::read(concat!(env!("CARGO_MANIFEST_DIR"), "/src/fixtures/fiji/config.cbor")).unwrap();
    let m = Map::read(&config).unwrap();
    let ring = [
        (17800.3, -1700.1),
        (17900.7, -1700.1),
        (17900.7, -1690.2),
        (17850.1, -1680.3),
    ];
    let kept = m.thinned(&m.clipped(&ring));
    let xs = kept.iter().map(|q| q.0);
    let wide = xs.clone().fold(f64::NEG_INFINITY, f64::max) - xs.fold(f64::INFINITY, f64::min);
    let drawn = |least: f64| {
        let items = C::A(vec![C::M(vec![("p", cbor_points(&ring)), ("l", C::F(least))])]);
        crate::rings(&config, &items.bytes()).unwrap().contains(&b'*')
    };
    assert!(drawn(wide));
    assert!(!drawn(wide.next_up()));
}

#[rustfmt::skip]
const CUT: [u64; 132] = [
    0x3fc2492492492492, 0x3fd6e9941c01d2cf, 0x4010f876ccdf6cda, 0x4005bf0a8b145769,
    0x400921fb54442d18, 0xbfd2492492492492, 0x3fc2492492492492, 0xbfa545ea0d9b05d8,
    0x3fb999999999999a, 0x3fd5555555555555, 0x3fc2492492492492, 0x3fd6e9941c01d2cf,
    0x3fc2492492492492, 0xbfa545ea0d9b05d8, 0xbffbb67ae8584caa, 0x3fbc71c71c71c71c,
    0xc01199999999999a, 0x40170da740da740d, 0x3feccccccccccccd, 0x3fe9679f3e49e877,
    0x4010f876ccdf6cda, 0x4005bf0a8b145769, 0x400921fb54442d18, 0xbfd2492492492492,
    0x3feccccccccccccd, 0xbfba6b29a82ae8fa, 0x3fb999999999999a, 0x3fd5555555555555,
    0x3feccccccccccccd, 0x3fe9679f3e49e877, 0x3feccccccccccccd, 0xbfba6b29a82ae8fa,
    0xbffbb67ae8584caa, 0x3fbc71c71c71c71c, 0xc01199999999999a, 0x40170da740da740d,
    0xbfd5555555555555, 0x3feb662c2551b140, 0x3fb999999999999a, 0x3fd5555555555555,
    0x4010f876ccdf6cda, 0x4005bf0a8b145769, 0x400921fb54442d18, 0xbfd2492492492492,
    0xbfd5555555555555, 0xbf66be508ab2cf00, 0xbfd5555555555555, 0x3feb662c2551b140,
    0xbfd5555555555555, 0xbf66be508ab2cf00, 0xbffbb67ae8584caa, 0x3fbc71c71c71c71c,
    0xc01199999999999a, 0x40170da740da740d, 0xbfca1853bafaa040, 0x3fe6666666666666,
    0x3fe794aa856df65c, 0x3fe6666666666666, 0x4010f876ccdf6cda, 0x4005bf0a8b145769,
    0x400c05e8377fe154, 0x3fe6666666666666, 0xc0001483b1f1e776, 0x3fe6666666666666,
    0xc01199999999999a, 0x40170da740da740d, 0xbfca1853bafaa040, 0x3fe6666666666666,
    0x3fb999999999999a, 0x3fd5555555555555, 0x3fe794aa856df65c, 0x3fe6666666666666,
    0x400c05e8377fe154, 0x3fe6666666666666, 0x400921fb54442d18, 0xbfd2492492492492,
    0xbffbb67ae8584caa, 0x3fbc71c71c71c71c, 0xc0001483b1f1e776, 0x3fe6666666666666,
    0xbfd7a7be5f9c6dd0, 0x3feccccccccccccd, 0x3ff1594741de47ae, 0x3feccccccccccccd,
    0x4010f876ccdf6cda, 0x4005bf0a8b145769, 0x400c9c0970bc39d6, 0x3feccccccccccccd,
    0xc000d5da57d47655, 0x3feccccccccccccd, 0xc01199999999999a, 0x40170da740da740d,
    0xbfd7a7be5f9c6dd0, 0x3feccccccccccccd, 0x3fb999999999999a, 0x3fd5555555555555,
    0x3ff1594741de47ae, 0x3feccccccccccccd, 0x400c9c0970bc39d6, 0x3feccccccccccccd,
    0x400921fb54442d18, 0xbfd2492492492492, 0xbffbb67ae8584caa, 0x3fbc71c71c71c71c,
    0xc000d5da57d47655, 0x3feccccccccccccd, 0xbfe121a970ddc5c4, 0x3ff199999999999a,
    0x3ff6e8394105942e, 0x3ff199999999999a, 0x4010f876ccdf6cda, 0x4005bf0a8b145769,
    0x400d322aa9f8925a, 0x3ff199999999999a, 0xc0019730fdb70535, 0x3ff199999999999a,
    0xc01199999999999a, 0x40170da740da740d, 0xbfe121a970ddc5c4, 0x3ff199999999999a,
    0x3fb999999999999a, 0x3fd5555555555555, 0x3ff6e8394105942e, 0x3ff199999999999a,
    0x400d322aa9f8925a, 0x3ff199999999999a, 0x400921fb54442d18, 0xbfd2492492492492,
    0xbffbb67ae8584caa, 0x3fbc71c71c71c71c, 0xc0019730fdb70535, 0x3ff199999999999a,
];

#[rustfmt::skip]
const DENSIFIED: [u64; 136] = [
    0xc0912f3bdd576f12, 0x4080387e736c557d, 0xc08f6f2ce601934e, 0x407de80fa61919e2,
    0xc08c7fe211544879, 0x407b5f22655988cb, 0xc08990973ca6fda4, 0x4078d6352499f7b3,
    0xc086a14c67f9b2d0, 0x40764d47e3da669c, 0xc083b201934c67fa, 0x4073c45aa31ad584,
    0xc080c2b6be9f1d26, 0x40713b6d625b446c, 0xc07ba6d7d3e3a4a2, 0x406d6500433766a8,
    0xc075c8422a890ef8, 0x40685325c1b8447a, 0xc06fd359025cf29c, 0x4063414b4039224c,
    0xc064162dafa7c748, 0x405c5ee17d740034, 0xc050b204b9e537e0, 0x40523b2c7a75bbd8,
    0x403b2147ae147ae2, 0x40402eeeeeeeeeee, 0x405e3271e4d976e8, 0x4049d51a9ef5715c,
    0x406ace48ef16e78b, 0x4051bda3277df9e4, 0x407341ac75e089d1, 0x405690b8ff813b1b,
    0x40791c3474359fdd, 0x405b63ced7847c52, 0x407ef6bc728ab5e9, 0x40601b7257c3dec4,
    0x408268a2386fe5fa, 0x406284fd43c57f60, 0x408555e6379a7100, 0x4064ee882fc71ffa,
    0x4088432a36c4fc06, 0x406758131bc8c096, 0x408b306e35ef870b, 0x4069c19e07ca6130,
    0x408e1db2351a1212, 0x406c2b28f3cc01cc, 0x4090857b1a224e8c, 0x406e94b3dfcda268,
    0x4091fc1d19b7940f, 0x40707f1f65e7a182, 0x40906dd3f1252923, 0x4064d6e809179584,
    0x408dbf1591257c6f, 0x40515f228cbfd008, 0x408aa2834000a697, 0xc03bbe2be2be2be2,
    0x4087aef56e24e40c, 0xc038fd97472b4e22, 0x4084bb679c492181, 0xc0363d02ab987062,
    0x4081c7d9ca6d5ef6, 0xc0337c6e100592a2, 0x407da897f12338d5, 0xc030bbd97472b4e2,
    0x4077c17c4d6bb3be, 0xc02bf689b1bfae44, 0x4071da60a9b42ea8, 0xc02675607a99f2c4,
    0x4067e68a0bf95324, 0xc020f43743743744, 0x405830a5891491f0, 0xc016e61c189cf788,
    0x400286df46cfb200, 0xc007c79354a30110, 0xc057083794a796c8, 0xbfcc2ee780c13100,
    0xc067525311c2d58c, 0x400441b6648adaf0, 0xc07190452c98efde, 0x4015232da090e478,
    0xc0777760d05074f2, 0x402012c0076e2dbc, 0xc07d5e7c7407fa0c, 0x402593e93e93e93e,
    0xc081830ec4af0284, 0x4053d92296a44b8c, 0xc08456df4f5a0802, 0x40627fe402bb0cf8,
    0xc0872aafda050d81, 0x406b1336ba23f42a, 0xc089fe8064b012ff, 0x4071d344b8c66dae,
    0xc08cd250ef5b187d, 0x40761cee147ae147, 0xc08fa6217a061dfc, 0x407a6697702f54e0,
    0xc0913cf9025891bd, 0x407eb040cbe3c879, 0xc092a6e147ae147c, 0x40817cf513cc1e09,
    0x4091fc1d19b7940f, 0x40707f1f65e7a182, 0x40906dd3f1252923, 0x4064d6e809179584,
    0x408dbf1591257c6f, 0x40515f228cbfd008, 0x408aa2834000a697, 0xc03bbe2be2be2be2,
    0x4087aef56e24e40c, 0xc038fd97472b4e22, 0x4084bb679c492181, 0xc0363d02ab987062,
    0x4081c7d9ca6d5ef6, 0xc0337c6e100592a2, 0x407da897f12338d5, 0xc030bbd97472b4e2,
    0x4077c17c4d6bb3be, 0xc02bf689b1bfae44, 0x4071da60a9b42ea8, 0xc02675607a99f2c4,
    0x4067e68a0bf95324, 0xc020f43743743744, 0x405830a5891491f0, 0xc016e61c189cf788,
    0x400286df46cfb200, 0xc007c79354a30110, 0xc057083794a796c8, 0xbfcc2ee780c13100,
    0xc067525311c2d58c, 0x400441b6648adaf0, 0xc07190452c98efde, 0x4015232da090e478,
    0xc0777760d05074f2, 0x402012c0076e2dbc, 0xc07d5e7c7407fa0c, 0x402593e93e93e93e,
];

#[rustfmt::skip]
const THINNED: [u64; 80] = [
    0x4068ce544ccd6223, 0x40c8839f4027b529, 0x408a1df5f7f0bf7d, 0x40c82d69574eac5f,
    0x409178e28d4a9e65, 0x40c7e62b2577e847, 0x408a9f7645589b59, 0x40c7b7891ee2ba1e,
    0xc03d009b6ed1111d, 0x40c7a7d30509b46d, 0xc0967ec5addaf8f1, 0x40c7b9293748d572,
    0xc0a89ea25648b2d7, 0x40c7e933053ad59e, 0xc0b2db38367152a9, 0x40c8316ffba312e9,
    0xc0b7c2b03388dcf9, 0x40c888192af5f59e, 0xc0b99e6443373480, 0x40c8e173ea102bdf,
    0xc0b76aa602812ac0, 0x40c931683b997908, 0xc0b0c501ce97a1b0, 0x40c96d23d51a3b7a,
    0xc09844e3513f2f00, 0x40c98c91112054df, 0x409e0a4f109436ac, 0x40c98b6f0d2d3ae2,
    0x40b61d7b3b50bcb7, 0x40c969e509d2ebd1, 0x40c1be1248602ee2, 0x40c92c7d1aad0f07,
    0x40c6a48deebfdd44, 0x40c8db86de490206, 0x40c8bfeca9adbfda, 0x40c881f7878b33e3,
    0x40c7654ead746f2e, 0x40c82bee32096aee, 0x40c26597f2c6a96b, 0x40c7e50fe45388d8,
    0x40b441146bf546bf, 0x40c7b6f4182f853d, 0xc06f6d5d4a820877, 0x40c7a7d8644c57bc,
    0xc0b82b85997e58c6, 0x40c7b9c8425ebf9c, 0xc0c7024d785a348e, 0x40c7ea56358b7e18,
    0xc0cf93c60f938e41, 0x40c832efe7f54cc2, 0xc0d228fabb519eaf, 0x40c889c1dcf75f4e,
    0xc0d21cd28d3bb678, 0x40c8e30be6bd56a2, 0xc0ceec8baa1e8306, 0x40c932b84ad990ed,
    0xc0c4cb44daa14a97, 0x40c96dfe7b0028a9, 0xc0abd01b817c2ce2, 0x40c98cd8b5de21ae,
    0x40b1b6abe9f9f645, 0x40c98b19fe6d9397, 0x40c87d1ed44e99bd, 0x40c968fecab1fe95,
    0x40d2d73754ff3ba7, 0x40c92b24d4d7e67b, 0x40d73149a915cbf9, 0x40c8d9eb2a3fd24f,
    0x40d8899bb87df2fb, 0x40c880501e29e5cd, 0x40d6809d372fb4dc, 0x40c82a7461d91504,
    0x40d12de7cbaf50ee, 0x40c7e3f6cff3ddcf, 0x40c246cdaf0fbbf7, 0x40c7b661ca95ab87,
    0xc084263bafd16c6b, 0x40c7a7e0aaa39f6b, 0xc0c5aabb1a2ac870, 0x40c7ba69fdf20963,
];
