//! The names nearest one the atlas lacks (names.typ's nearest-names): each place's keys, folded,
//! measured against the name as folded, as Typst measured them (lengths in UTF-8 bytes, letters
//! as Typst's `clusters`: unicode-segmentation's extended graphemes, at Typst's version)

use unicode_segmentation::UnicodeSegmentation;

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

/// Levenshtein's table's rows, kept from key to key
struct Measure {
    rows: (Vec<i64>, Vec<i64>),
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
        let (row, next) = (&mut self.rows.0, &mut self.rows.1);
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

/// Each place near `key` (its keys `places`, in their order): its index, its least distance
/// and its keys' indices at that distance; a key a letter or two from the name (its length,
/// in bytes, within a sixth of the name's), or its own words a letter or two from the name's
/// (within a quarter of theirs)
pub(crate) fn nearest(key: &str, places: &[Vec<&str>]) -> Vec<(usize, i64, Vec<usize>)> {
    let own = own_words(key);
    let len = key.len() as i64;
    let own_len_of_key = own.len() as i64;
    let (whole, part) = ((len.div_euclid(6)).max(1), (own_len_of_key.div_euclid(4)).max(1));
    let mut measure = Measure {
        rows: (Vec::new(), Vec::new()),
    };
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
