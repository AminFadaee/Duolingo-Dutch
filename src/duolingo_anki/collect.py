import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from duolingo_anki.decks import ListSource, NT2LexSource
from duolingo_anki.levels import ARTICLE, LEVELS, Evidence, NT2Lex
from duolingo_anki.lexicon import noun_article
from duolingo_anki.senses import common_senses

EXCLUDED_TAGS = ("SPEC", "VZ(fin)", "TW")
WIKTIONARY_POS = {"N": "noun", "WW": "verb", "ADJ": "adj", "BW": "adv", "VZ": "prep", "VNW": "pron", "VG": "conj", "TSW": "intj"}
MAX_GLOSS_PARTS = 3
MAX_GLOSS_WORDS = 4
OUTSIDE_PARENTHESES = re.compile(r"[,;](?![^()]*\))")
LONG_PARENTHESIS = re.compile(r"\s*\((?:[^()\s]+\s+){2,}[^()]*\)")
UNCLOSED_PARENTHESIS = re.compile(r"\s*\([^)]*$")
LEADING_ARTICLE = re.compile(r"^(?:a|an|the)\s+", re.IGNORECASE)
COMMENT = "#"
PRONOMINAL = "pronominal"


class Skip(StrEnum):
    IN_OTHER_DECK = "in a deck it complements"
    FORM_OF_OTHER_DECK = "a form of a word in a deck it complements"
    NOT_IN_WIKTIONARY = "not in Wiktionary"
    ONLY_A_FORM = "only a form of another word in Wiktionary"
    RARE = "below the frequency threshold"
    DUPLICATE = "listed twice"


@dataclass(frozen=True)
class Meaning:
    entry: dict
    senses: list[str]


@dataclass(frozen=True)
class Candidate:
    key: str
    dutch: str
    translation: str
    tag: str


@dataclass
class Collection:
    words: list[Candidate] = field(default_factory=list)
    skipped: dict[Skip, list[str]] = field(default_factory=lambda: defaultdict(list))
    keys: set[str] = field(default_factory=set)

    def add(self, candidate: Candidate) -> None:
        if candidate.key in self.keys:
            self.skipped[Skip.DUPLICATE].append(candidate.dutch)
        else:
            self.keys.add(candidate.key)
            self.words.append(candidate)


def covered_words(lexicons: list[list[dict]], pos: str | None = None) -> set[str]:
    words = set()
    for lexicon in lexicons:
        for entry in lexicon:
            for headword in entry.get("headwords", []):
                if pos is None or headword.get("pos") == pos:
                    for word in (headword["word"], headword.get("lemma", headword["word"])):
                        words.add(word.lower().replace("|", ""))
    return words


def senses_of(entry: dict) -> list[str]:
    return common_senses(entry) or [
        gloss.split(";", 1)[1].strip() for sense in entry.get("senses", []) if PRONOMINAL in sense.get("tags", [])
        for gloss in sense.get("glosses", [])[-1:] if ";" in gloss
    ]


def spellings(word: str) -> list[str]:
    return list(dict.fromkeys((word, word.lower(), word.capitalize())))


def references(entry: dict) -> list[str]:
    targets = [target["word"] for sense in entry.get("senses", []) for key in ("form_of", "alt_of") for target in sense.get(key, [])]
    targets += [
        synonym["word"] for sense in entry.get("senses", []) for synonym in sense.get("synonyms", [])
        if "synonym-of" in synonym.get("tags", [])
    ]
    return targets


def short_gloss(senses: list[str]) -> str:
    parts = {}
    for part in OUTSIDE_PARENTHESES.split(LONG_PARENTHESIS.sub("", UNCLOSED_PARENTHESIS.sub("", senses[0]))):
        if part := LEADING_ARTICLE.sub("", part.strip()):
            parts.setdefault(part.lower().removeprefix("to "), part)
    short = [part for part in parts.values() if len(part.split()) <= MAX_GLOSS_WORDS]
    return ", ".join((short or list(parts.values()))[:MAX_GLOSS_PARTS])


def plurals(entry: dict) -> list[str]:
    return [form["form"] for form in entry.get("forms", []) if entry.get("pos") == "noun" and "plural" in form.get("tags", [])]


def excluded(tags: set[str]) -> bool:
    return any(all(tag.startswith(prefix) for tag in tags) for prefix in EXCLUDED_TAGS)


def parse_line(line: str) -> tuple[str, str] | None:
    line = line.strip()
    if not line or line.startswith(COMMENT):
        return None
    word, _, gloss = line.partition("=")
    return ARTICLE.sub("", word.strip()), gloss.strip()


class Collector:
    def __init__(
        self,
        nt2lex: NT2Lex,
        wiktionary: dict[str, list[dict]],
        covered: set[str],
        covered_nouns: set[str],
        plural_of: dict[str, list[str]],
        frequency: Callable[[str], float],
    ):
        self.nt2lex = nt2lex
        self.wiktionary = wiktionary
        self.covered = covered
        self.covered_nouns = covered_nouns
        self.covered_singulars = {owner.lower() for owners in plural_of.values() for owner in owners}
        self.frequency = frequency

    def entries(self, word: str) -> list[dict]:
        return [entry for spelling in spellings(word) for entry in self.wiktionary.get(spelling, [])]

    def overlap(self, word: str) -> Skip | None:
        if word.lower() in self.covered:
            return Skip.IN_OTHER_DECK
        entries = self.entries(word)
        bases = set() if any(senses_of(entry) for entry in entries) else {target.lower() for entry in entries for target in references(entry)}
        forms = {plural.lower() for entry in entries for plural in plurals(entry)}
        if bases & self.covered or forms & self.covered_nouns or word.lower() in self.covered_singulars:
            return Skip.FORM_OF_OTHER_DECK
        return None

    def meaning(self, word: str, pos: str | None = None) -> Meaning | Skip:
        entries = self.entries(word)
        if not entries:
            return Skip.NOT_IN_WIKTIONARY
        if own := [entry for entry in entries if senses_of(entry)]:
            entry = next((entry for entry in own if entry.get("pos") == pos), own[0])
            return Meaning(entry, senses_of(entry))
        for entry in entries:
            for target in references(entry):
                if senses := next((senses_of(other) for other in self.entries(target) if senses_of(other)), None):
                    return Meaning(entry, senses)
        return Skip.ONLY_A_FORM

    def zipf(self, entry: dict) -> float:
        forms = [form["form"] for form in entry.get("forms", []) if " " not in form["form"]] if entry.get("pos") == "verb" else []
        return max(self.frequency(word) for word in (entry["word"], *forms))

    def candidate(self, meaning: Meaning, gloss: str, tag: str | None) -> Candidate:
        word = meaning.entry["word"]
        article = noun_article(meaning.entry) if meaning.entry.get("pos") == "noun" else None
        translation = gloss or short_gloss(meaning.senses)
        return Candidate(word.lower(), f"{article} {word}" if article else word, translation, tag or "")

    def listed(self, source: ListSource, lines: list[str], collection: Collection) -> None:
        for word, gloss in filter(None, map(parse_line, lines)):
            if skip := self.overlap(word):
                collection.skipped[skip].append(word)
            elif isinstance(meaning := self.meaning(word), Meaning):
                collection.add(self.candidate(meaning, gloss, source.tag))
            elif gloss:
                collection.add(Candidate(word.lower(), word, gloss, source.tag or ""))
            else:
                collection.skipped[meaning].append(word)

    def from_nt2lex(self, source: NT2LexSource, collection: Collection) -> None:
        ranked = []
        for word, by_tag in self.nt2lex.evidence.items():
            spread = {tag: evidence for tag, evidence in by_tag.items() if evidence.spread}
            if not spread or " " in word or len(word) < 2 or excluded(self.nt2lex.tags[word]):
                continue
            if skip := self.overlap(word):
                collection.skipped[skip].append(word)
                continue
            tag = min(spread, key=lambda tag: spread[tag].key())
            meaning = self.meaning(word, WIKTIONARY_POS.get(tag))
            if isinstance(meaning, Skip):
                collection.skipped[meaning].append(word)
            elif (zipf := self.zipf(meaning.entry)) < source.min_zipf:
                collection.skipped[Skip.RARE].append(word)
            else:
                level = LEVELS.index(min(spread.values(), key=Evidence.key).level)
                ranked.append((level, -zipf, word, self.candidate(meaning, "", source.tag)))
        for *_, candidate in sorted(ranked, key=lambda item: item[:3]):
            collection.add(candidate)


def collect(collector: Collector, lists: list[tuple[ListSource, list[str]]], nt2lex: NT2LexSource | None) -> Collection:
    collection = Collection()
    for source, lines in lists:
        collector.listed(source, lines, collection)
    if nt2lex:
        collector.from_nt2lex(nt2lex, collection)
    return collection
