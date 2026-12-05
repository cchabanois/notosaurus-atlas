"""Names as the atlas keeps them (tools/atlas.py): folded as a map looks for them (lib.typ's
fold, the same), in the page's languages (Natural Earth's, CLDR's, Wikidata's), a place's own."""

import re
import unicodedata

LANGUAGES = ("FR", "EN", "DE", "ES", "IT", "PT")  # the page's languages
CLDR_LANGUAGES = ("fr", "en", "de", "es", "it", "pt")


def _letters() -> dict[str, str]:
    """Each lower-case Latin letter with a mark, as its plain letters ("é": "e", "œ": "oe"):
    the one table both folds use (this one, lib.typ's: given in atlas.cbor), Typst having no
    Unicode decomposition."""
    table = {"œ": "oe", "æ": "ae", "ß": "ss", "ø": "o", "ł": "l", "đ": "d", "ħ": "h", "ı": "i", "ŀ": "l"}
    for code in range(0xC0, 0x250):
        letter = chr(code)
        if letter != letter.lower() or letter in table:
            continue
        plain = unicodedata.normalize("NFKD", letter).encode("ascii", "ignore").decode()
        if plain and plain != letter:
            table[letter] = plain
    return table


LETTERS = _letters()


def fold(text: str) -> str:
    """A name as it is looked for (lib.typ's fold, the same): lower case, its marked letters
    plain (LETTERS), its hyphens, apostrophes and dots spaces, its spaces single."""
    plain = "".join(LETTERS.get(c, c) for c in text.lower())
    return re.sub(r"\s+", " ", re.sub(r"[-'’.]", " ", plain)).strip()


def names(properties: dict, own: str, *more: str) -> list[str]:
    """A place's names, the page's languages first (in LANGUAGES' order), its own, distinct."""
    found = [properties.get(f"NAME_{lang}") or properties.get(f"name_{lang.lower()}") or "" for lang in LANGUAGES]
    return list(dict.fromkeys(n.strip() for n in [*found, own, *more] if n and n.strip()))


def in_languages(properties: dict) -> dict[str, str]:
    """A Natural Earth feature's name in each of the page's languages, by language (fr, en…)."""
    found = {
        lang.lower(): properties.get(f"NAME_{lang}") or properties.get(f"name_{lang.lower()}") for lang in LANGUAGES
    }
    return {lang: name.strip() for lang, name in found.items() if name and name.strip()}


def wikidata_languages(entity: dict) -> dict[str, str]:
    """A Wikidata item's label in each of the page's languages (Brazil's Portuguese when
    Portugal's is missing), by language."""
    said = entity.get("labels", {})
    found = {lang: said[lang]["value"] for lang in CLDR_LANGUAGES if lang in said}
    if "pt" not in found and "pt-br" in said:
        found["pt"] = said["pt-br"]["value"]
    return found


def tagged(item: dict, *sources: dict) -> dict:
    """`item` with its name in each of the page's languages ("ln": an index in its names "n" for
    fr, en, de, es, it, pt; -1 when none), the first source that has one giving it (a name
    added to its names, and keys, when it lacks it): a map writes a place in its page's
    language. Nothing when no source has any."""
    chosen = [next((src[lang] for src in sources if src.get(lang)), "") for lang in CLDR_LANGUAGES]
    if not any(chosen):
        item.pop("ln", None)
        return item
    for name in chosen:
        if name and name not in item["n"]:
            item["n"].append(name)
            item["k"] = sorted(set(item["k"]) | {fold(name)})
    item["ln"] = [item["n"].index(name) if name else -1 for name in chosen]
    return item


def usual_in_languages(usual: dict, code: str) -> dict[str, str]:
    """A code's usual name (CLDR's) in each of the page's languages, by language."""
    return {lang: usual[f"{code}@{lang}"][0] for lang in CLDR_LANGUAGES if f"{code}@{lang}" in usual}


def bare(name: str) -> str:
    """A name without the years OHM writes after it: « Japan (1953-1968) »."""
    return re.sub(r"\s*\(\d{4}\s*[-–]\s*(\d{4})?\)$", "", name)


def english(tags: dict) -> str:
    return bare(tags.get("name:en") or tags.get("name") or "")


def named(all_names: list[str], extra: dict) -> dict:
    return {"n": all_names, "k": sorted({fold(n) for n in all_names})} | extra
