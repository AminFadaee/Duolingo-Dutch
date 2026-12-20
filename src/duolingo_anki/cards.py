import html
import re
from collections import defaultdict

LEADING_ARTICLE = re.compile(r"^(de|het) (?=\S+$)")
ARTICLE = re.compile(r"^(?:de|het) ")
NOUN_ARTICLE = re.compile(r"^(?:de|het|de/het) ")
NOTE = re.compile(r"\([^)]*\)")
ALTERNATIVES = re.compile(r"\s*/\s*")
AFFIX = re.compile(r"^-|\w-(\(|$)")
PATTERN_MARKERS = ("...", "…", "+")
WORD = re.compile(r"[\w'-]+")
TAG_UNSAFE = re.compile(r"[^\w-]+")
FINAL_D = re.compile(r"d\b")
GLOSS_PREFIX = re.compile(r"^(?:to|the|a|an) ")
PARTS_OF_SPEECH = {
    "noun": "Noun",
    "name": "Name",
    "verb": "Verb",
    "adj": "Adjective",
    "adv": "Adverb",
    "pron": "Pronoun",
    "num": "Number",
    "det": "Determiner",
    "article": "Determiner",
    "prep": "Preposition",
    "prep_phrase": "Phrase",
    "circumpos": "Preposition",
    "conj": "Conjunction",
    "intj": "Interjection",
    "phrase": "Phrase",
}


def display_text(dutch: str, headwords: list[dict]) -> str:
    match = LEADING_ARTICLE.match(dutch)
    if not match or len(headwords) != 1:
        return dutch
    headword = headwords[0]
    article = headword.get("noun", {}).get("article")
    if article in ("de", "het") and headword.get("lemma") == headword["word"] and article != match.group(1):
        return f"{article} {dutch[match.end():]}"
    return dutch


def english_text(dutch: str, headwords: list[dict], translations: list[str]) -> str:
    text = "; ".join(translations)
    if not NOUN_ARTICLE.match(dutch) or GLOSS_PREFIX.match(text.lower()):
        return text
    if any(headword.get("pos") in ("verb", "phrase") for headword in headwords):
        return text
    return f"the {text}"


def is_separable(headword: dict) -> bool:
    particle = headword.get("verb", {}).get("particle")
    return bool(particle) and " " not in headword["word"] and headword["word"].startswith(particle)


def is_verb_phrase(headword: dict) -> bool:
    return bool(headword.get("verb", {}).get("particle")) and not is_separable(headword)


def article_twins(translations: dict[str, list[str]]) -> dict[str, str]:
    twins = {}
    for dutch, glosses in translations.items():
        if match := ARTICLE.match(dutch):
            bare = dutch[match.end():]
            if {f"the {gloss.lower()}" for gloss in translations.get(bare, [])} & {gloss.lower() for gloss in glosses}:
                twins[bare] = dutch
    return twins


def merged_translations(glosses: list[str], twin_glosses: list[str]) -> list[str]:
    known = {gloss.lower() for gloss in glosses}
    extra = [gloss for gloss in twin_glosses if f"the {gloss.lower()}" not in known]
    return list(dict.fromkeys(glosses + extra))


def gloss_key(item: str) -> str:
    return GLOSS_PREFIX.sub("", " ".join(NOTE.sub("", item).lower().split()))


def repeats(item: str, earlier: str) -> bool:
    if item == earlier:
        return True
    if " " in earlier or not earlier:
        return False
    return item in {f"{earlier}ing", f"{earlier.removesuffix('e')}ing", f"{earlier}{earlier[-1]}ing"}


def distinct_glosses(glosses: list[str]) -> list[str]:
    seen, result = [], []
    for gloss in glosses:
        items = [item.strip() for item in gloss.split(",")]
        kept = [item for item in items if not any(repeats(gloss_key(item), key) for key in seen)] if result else items
        seen += [gloss_key(item) for item in items]
        if kept:
            result.append(gloss if kept == items else ", ".join(kept))
    return result


def corrected(words: list[dict], overrides: dict) -> list[dict]:
    glosses, removed = overrides["glosses"], set(overrides["removed"])
    found = {(word["dutch"], word["translation"]) for word in words}
    stale = [f"{dutch}: {wrong}" for dutch, fixes in glosses.items() for wrong in fixes if (dutch, wrong) not in found]
    stale += [dutch for dutch in sorted(removed) if dutch not in {word["dutch"] for word in words}]
    if stale:
        raise ValueError(f"Word overrides no longer match the word list: {', '.join(stale)}")
    return [
        {**word, "translation": glosses.get(word["dutch"], {}).get(word["translation"], word["translation"])}
        for word in words
        if word["dutch"] not in removed
    ]


def alternatives(dutch: str) -> list[str]:
    if any(marker in dutch for marker in PATTERN_MARKERS) or AFFIX.search(dutch):
        return []
    text = " ".join(NOTE.sub("", dutch).replace("|", "").split())
    return [part for part in ALTERNATIVES.split(text) if part]


def pinned(lexicon: dict[str, list[dict]], articles: dict[str, str]) -> dict[str, list[dict]]:
    stale = [
        dutch for dutch, article in articles.items()
        if not (nouns := [headword for headword in lexicon.get(dutch, []) if headword.get("noun")])
        or all(headword["noun"].get("article") == article for headword in nouns)
    ]
    if stale:
        raise ValueError(f"Article overrides no longer needed or matching the word list: {', '.join(stale)}")
    return {
        dutch: [
            {**headword, "noun": {**headword["noun"], "article": articles[dutch]}} if dutch in articles and headword.get("noun") else headword
            for headword in headwords
        ]
        for dutch, headwords in lexicon.items()
    }


def spoken_text(dutch: str) -> str | None:
    return ", ".join(alternatives(dutch)) or None


def typed_text(dutch: str) -> str | None:
    return next(iter(alternatives(dutch)), None)


def sound_key(text: str) -> str:
    return FINAL_D.sub("t", text.lower().replace("ei", "ij").replace("au", "ou"))


def sound_alikes(spoken: dict[str, str]) -> set[str]:
    groups = defaultdict(set)
    for dutch, text in spoken.items():
        groups[sound_key(text)].add(text.lower())
    return {dutch for dutch, text in spoken.items() if len(groups[sound_key(text)]) > 1}


def listenable(headwords: list[dict]) -> bool:
    return not headwords or any(headword.get("pos") != "name" for headword in headwords)


def forms(headword: dict) -> str:
    if noun := headword.get("noun"):
        base = " ".join(part for part in (noun.get("article"), headword["lemma"]) if part)
        return " · ".join(part for part in (base, noun.get("plural"), noun.get("diminutive")) if part)
    if verb := headword.get("verb"):
        infinitive, past, participle = verb["infinitive"], verb.get("past_singular"), verb.get("past_participle")
        if is_verb_phrase(headword):
            fixed = verb["particle"]
            infinitive = headword["word"]
            past = past and f"{past} {fixed}"
            participle = participle and f"{fixed} {participle}"
        if participle and verb.get("auxiliary"):
            participle = f"{participle} ({verb['auxiliary']})"
        return " · ".join(part for part in (infinitive, past, participle) if part)
    if adjective := headword.get("adjective"):
        return " · ".join(part for part in (headword["lemma"], adjective.get("comparative"), adjective.get("superlative")) if part)
    if headword.get("lemma") and headword["lemma"] != headword["word"]:
        return headword["lemma"]
    return ""


def forms_html(headwords: list[dict]) -> str:
    lines = dict.fromkeys(line for headword in headwords if (line := forms(headword)))
    return "<br>".join(html.escape(line) for line in lines)


def highlight(sentence: str, match: str) -> str:
    wanted = {word.lower() for word in WORD.findall(match)}
    parts = []
    position = 0
    for found in WORD.finditer(sentence):
        parts.append(html.escape(sentence[position:found.start()]))
        word = html.escape(found.group())
        parts.append(f"<b>{word}</b>" if found.group().lower() in wanted else word)
        position = found.end()
    parts.append(html.escape(sentence[position:]))
    return "".join(parts)


def tag(prefix: str, *parts: str) -> str:
    return "::".join([prefix, *(TAG_UNSAFE.sub("_", part).strip("_") for part in parts)])


def word_tags(prefix: str, skills: list[str], headwords: list[dict], machine_translated: bool, level: dict | None = None) -> list[str]:
    tags = [tag(prefix, skill) for skill in skills if skill]
    if level:
        tags.append(tag(prefix, "Level", level["level"], level["tier"]))
    tags += [tag(prefix, PARTS_OF_SPEECH[pos]) for headword in headwords if (pos := headword.get("pos")) in PARTS_OF_SPEECH]
    if any(is_separable(headword) for headword in headwords):
        tags.append(tag(prefix, "Separable_verb"))
    if machine_translated:
        tags.append(tag(prefix, "Machine_translated"))
    return sorted(set(tags))
