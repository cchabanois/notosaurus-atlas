//! The names nearest one the atlas lacks (names.typ's nearest-names): each place's keys, folded,
//! measured against the name as folded, as Typst measured them (lengths in UTF-8 bytes, letters
//! as Typst's `clusters`: unicode-segmentation's extended graphemes, at Typst's version)

use unicode_segmentation::UnicodeSegmentation;

use crate::cbor::Reader;

/// A word a name of a place shares with others of its kind ("détroit", "strait", "mer",
/// "golfe", "de"): what is left is its own ("ormuz" of "détroit d'Ormuz")
fn common(word: &str) -> bool {
    matches!(
        word,
        "detroit"
            | "detroits"
            | "strait"
            | "straits"
            | "channel"
            | "passage"
            | "pas"
            | "canal"
            | "canale"
            | "canals"
            | "kanal"
            | "strasse"
            | "stretto"
            | "estrecho"
            | "estreito"
            | "golfe"
            | "gulf"
            | "golfo"
            | "baie"
            | "bay"
            | "bahia"
            | "bucht"
            | "mer"
            | "sea"
            | "mar"
            | "mare"
            | "meer"
            | "see"
            | "ocean"
            | "oceano"
            | "lac"
            | "lake"
            | "lago"
            | "fleuve"
            | "river"
            | "riviere"
            | "rio"
            | "fluss"
            | "fiume"
            | "mont"
            | "monts"
            | "mount"
            | "mountains"
            | "montagne"
            | "montagnes"
            | "massif"
            | "monte"
            | "montes"
            | "monti"
            | "gebirge"
            | "desert"
            | "deserto"
            | "desierto"
            | "wuste"
            | "plaine"
            | "plain"
            | "ile"
            | "iles"
            | "island"
            | "islands"
            | "isla"
            | "isola"
            | "insel"
            | "ilha"
            | "peninsule"
            | "peninsula"
            | "of"
            | "the"
            | "de"
            | "du"
            | "des"
            | "d"
            | "la"
            | "le"
            | "les"
            | "l"
            | "di"
            | "del"
            | "della"
            | "dei"
            | "do"
            | "da"
            | "dos"
            | "das"
            | "von"
            | "der"
            | "die"
    )
}

/// A key's own words' length, in bytes, as joined by a space: its words but the common ones
fn own_len(key: &str) -> usize {
    let (mut len, mut words) = (0usize, 0usize);
    for w in key.split(' ').filter(|w| !common(w)) {
        len += w.len();
        words += 1;
    }
    len + words.saturating_sub(1)
}

/// A key's own words, joined by a space (names.typ's own-words, once)
fn own_words(key: &str) -> String {
    let mut out = String::with_capacity(key.len());
    for (n, w) in key.split(' ').filter(|w| !common(w)).enumerate() {
        if n > 0 {
            out.push(' ');
        }
        out.push_str(w);
    }
    out
}

/// Levenshtein's table's rows, kept from key to key: the last worked out (row), the one worked out
/// from it (next)
#[derive(Default)]
struct Measure {
    row: Vec<i64>,
    next: Vec<i64>,
}

impl Measure {
    /// How many letters `a` differs from `b` by (Levenshtein's distance), at most `most` (more:
    /// none): geometry.typ's distance, once
    fn distance(&mut self, a: &str, b: &str, most: i64) -> Option<i64> {
        // (an ASCII string without a carriage return: its bytes its clusters, sooner)
        if a.is_ascii() && b.is_ascii() && !a.contains('\r') && !b.contains('\r') {
            self.letters(a.as_bytes(), b.as_bytes(), most)
        } else {
            let (a, b): (Vec<&str>, Vec<&str>) = (a.graphemes(true).collect(), b.graphemes(true).collect());
            self.letters(&a, &b, most)
        }
    }

    fn letters<T: PartialEq>(&mut self, a: &[T], b: &[T], most: i64) -> Option<i64> {
        if (a.len() as i64 - b.len() as i64).abs() > most {
            return None;
        }
        let (row, next) = (&mut self.row, &mut self.next);
        row.clear();
        row.extend(0..=b.len() as i64);
        for (i, ca) in a.iter().enumerate() {
            next.clear();
            next.push(i as i64 + 1);
            let mut least = i as i64 + 1;
            for (j, cb) in b.iter().enumerate() {
                let v = (row[j + 1] + 1)
                    .min(next[j] + 1)
                    .min(row[j] + if ca == cb { 0 } else { 1 });
                least = least.min(v);
                next.push(v);
            }
            if least > most {
                return None;
            }
            std::mem::swap(row, next);
        }
        let last = *row.last().unwrap();
        if last > most { None } else { Some(last) }
    }
}

/// The places' keys `nearest` is given: each place's, folded
pub(crate) fn read_places<'a>(r: &mut Reader<'a>) -> Result<Vec<Vec<&'a str>>, String> {
    let n = r.array()?;
    let mut all = Vec::with_capacity(r.room(n));
    for _ in 0..n {
        let m = r.array()?;
        let mut keys = Vec::with_capacity(r.room(m));
        for _ in 0..m {
            keys.push(r.text()?);
        }
        all.push(keys);
    }
    Ok(all)
}

/// Each place near `key` (its keys `places`, in their order): its index, its least distance
/// and its keys' indices at that distance; a key a letter or two from the name (its length,
/// in bytes, within a sixth of the name's), or its own words a letter or two from the name's
/// (within a quarter of theirs)
pub(crate) fn nearest(key: &str, places: &[Vec<&str>]) -> Vec<(usize, i64, Vec<usize>)> {
    let own = own_words(key);
    let len = key.len() as i64;
    let own_len_of_key = own.len() as i64;
    let (whole, part) = ((len.div_euclid(6)).max(1), (own_len_of_key.div_euclid(4)).max(1));
    let mut measure = Measure::default();
    let mut found = Vec::new();
    for (i, keys) in places.iter().enumerate() {
        let mut best: Option<(i64, Vec<usize>)> = None;
        for (j, k) in keys.iter().enumerate() {
            let k_len = k.len() as i64;
            let mut d = if (k_len - len).abs() > whole {
                None
            } else {
                measure.distance(key, k, whole)
            };
            if d.is_none() && own_len_of_key >= 4 && k_len + part >= own_len_of_key {
                // (its own words' length first: words joined only when near)
                let o_len = own_len(k) as i64;
                if o_len > 0 && (o_len - own_len_of_key).abs() <= part {
                    d = measure.distance(&own, &own_words(k), part);
                }
            }
            if let Some(d) = d {
                match &mut best {
                    Some((b, at)) if d == *b => at.push(j),
                    Some((b, _)) if d > *b => {}
                    _ => best = Some((d, vec![j])),
                }
            }
        }
        if let Some((d, at)) = best {
            found.push((i, d, at));
        }
    }
    found
}

#[cfg(test)]
mod tests {
    use super::*;

    fn measure() -> Measure {
        Measure::default()
    }

    /// The graphemes' way, whatever the string
    fn by_graphemes(a: &str, b: &str, most: i64) -> Option<i64> {
        let (a, b): (Vec<&str>, Vec<&str>) = (a.graphemes(true).collect(), b.graphemes(true).collect());
        measure().letters(&a, &b, most)
    }

    #[test]
    fn ascii_as_graphemes() {
        let words = [
            "",
            "a",
            "ab",
            "ba",
            "abc",
            "kitten",
            "sitting",
            "ormuz",
            "hormuz",
            "mer noire",
            "a b",
            " ",
        ];
        let mut m = measure();
        for a in words {
            for b in words {
                for most in [0, 1, 2, 3, 10] {
                    assert_eq!(m.distance(a, b, most), by_graphemes(a, b, most), "{a:?} {b:?} {most}");
                }
            }
        }
        assert_eq!(m.distance("kitten", "sitting", 3), Some(3));
        assert_eq!(m.distance("kitten", "sitting", 2), None);
        assert_eq!(m.distance("", "abc", 3), Some(3));
    }

    #[test]
    fn letters_are_clusters() {
        let mut m = measure();
        // (\r\n one letter, as Typst's clusters: not the bytes' way)
        assert_eq!(m.distance("ab\r\n", "ab", 5), Some(1));
        assert_eq!(m.distance("a\r\nb", "a\nb", 5), Some(1));
        // (é one letter, composed or not; its bytes two or three)
        assert_eq!(m.distance("é", "e", 5), Some(1));
        assert_eq!(m.distance("e\u{301}", "e", 5), Some(1));
        assert_eq!(m.distance("é", "e\u{301}", 5), Some(1));
        assert_eq!(m.distance("orléans", "orleans", 5), Some(1));
    }

    #[test]
    fn common_words_left_out() {
        assert!(common("the") && common("detroit") && common("d") && !common("ormuz") && !common(""));
        assert_eq!(own_words("detroit d ormuz"), "ormuz");
        assert_eq!(own_words("the gulf of mexico"), "mexico");
        assert_eq!(own_words("mer de la manche"), "manche");
        assert_eq!(own_words("the sea"), "");
        assert_eq!(own_words("new  york"), "new  york");
        for key in [
            "detroit d ormuz",
            "the gulf of mexico",
            "the sea",
            "",
            "new  york",
            "rio de la plata",
        ] {
            assert_eq!(own_len(key), own_words(key).len(), "{key:?}");
        }
    }

    #[test]
    fn nearest_places() {
        let places: Vec<Vec<&str>> = vec![
            vec!["paris"],
            vec!["detroit d ormuz", "ormuz"],
            vec!["pariz", "parris", "parie"],
            vec!["london"],
            vec![],
        ];
        // (a letter off: each place at its least, its keys at it in their order)
        assert_eq!(nearest("parus", &places), [(0, 1, vec![0])]);
        assert_eq!(nearest("pariz", &places), [(0, 1, vec![0]), (2, 0, vec![0])]);
        assert_eq!(nearest("paris", &places), [(0, 0, vec![0]), (2, 1, vec![0, 1, 2])]);
        // (its own words a letter off the name's: "ormus" of "détroit d'Ormuz")
        assert_eq!(nearest("ormus", &places), [(1, 1, vec![0, 1])]);
        assert_eq!(nearest("strait of ormus", &places), [(1, 1, vec![0, 1])]);
        // (too far: none; a name of a few letters, a letter at most)
        assert!(nearest("berlin", &places).is_empty());
        assert!(nearest("pa", &places).is_empty());
        assert!(nearest("", &places).is_empty());
    }
}
