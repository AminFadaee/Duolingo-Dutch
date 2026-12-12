import json
import re
from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from pathlib import Path
from statistics import mean

NT2LEX_URL = "https://cental.uclouvain.be/cefrlex/static/resources/nl/NT2Lex-CGN-v01.tsv"
LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
NT2LEX_LEVELS = LEVELS[:5]
ABSENT = "-"
CGN_TAGS = {
    "noun": "N", "verb": "WW", "adj": "ADJ", "adv": "BW", "prep": "VZ", "pron": "VNW", "det": "VNW",
    "num": "TW", "conj": "VG", "intj": "TSW", "article": "LID", "name": "SPEC", "particle": "BW",
}
PART_TEMPLATES = {"compound", "com", "affix", "af", "prefix", "suffix", "confix"}
LINKS = ("", "s", "en", "e")
SUFFIXES = {"lijk", "heid", "ing", "isch", "baar", "loos", "zaam", "schap", "achtig"}
ARTICLE = re.compile(r"^(de|het)\s+", re.IGNORECASE)
NOTE = re.compile(r"\([^)]*\)")
TOKEN = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
DIAERESIS = str.maketrans("ëïöüä", "eioua")
MIN_PART = 3
ORDINAL_TAG = "TW(rang)"
ORDINAL_ENDINGS = ("ste", "de", "e")
LEMMA_STEPS = 2
MAX_DEPTH = 2
NAME_LEVEL = "A1"
ESSENTIAL_SHARE = 0.3
CORE_SHARE = 0.7
SHARES = {"A1": (0.45, 0.8)}
GROUPS = ("noun", "verb", "adj", "num")


class Basis(StrEnum):
    TEXTBOOKS = "textbooks"
    TEXTBOOK = "textbook"
    PARTS = "parts"
    NAME = "name"
    JUDGED = "judged"


class Tier(IntEnum):
    ESSENTIAL = 0
    CORE = 1
    EXTENDED = 2

    @property
    def label(self) -> str:
        return self.name.capitalize()


STUDY_PATH = tuple((level, tier.label) for level, tier in (
    ("A1", Tier.ESSENTIAL), ("A2", Tier.ESSENTIAL), ("A1", Tier.CORE), ("A2", Tier.CORE), ("B1", Tier.ESSENTIAL),
    ("A1", Tier.EXTENDED), ("B2", Tier.ESSENTIAL), ("A2", Tier.EXTENDED), ("B1", Tier.CORE), ("B2", Tier.CORE),
    ("C1", Tier.ESSENTIAL), ("B1", Tier.EXTENDED), ("C2", Tier.ESSENTIAL), ("B2", Tier.EXTENDED), ("C1", Tier.CORE),
    ("C2", Tier.CORE), ("C1", Tier.EXTENDED), ("C2", Tier.EXTENDED),
))


def study_order(dutch: str, levels: dict[str, dict]) -> tuple[int, float]:
    level = levels.get(dutch)
    if not level:
        return len(STUDY_PATH), 0.0
    return STUDY_PATH.index((level["level"], level["tier"])), -level.get("frequency", 0.0)


@dataclass(frozen=True)
class Evidence:
    level: str
    spread: bool

    def key(self) -> tuple[bool, int]:
        return not self.spread, LEVELS.index(self.level)


@dataclass(frozen=True)
class Graded:
    level: str
    basis: Basis
    parts: tuple[str, ...] = ()
    usage: float | None = None


@dataclass
class NT2Lex:
    evidence: dict[str, dict[str, Evidence]] = field(default_factory=dict)
    usage: dict[str, list[float]] = field(default_factory=dict)
    tags: dict[str, set[str]] = field(default_factory=dict)

    def __contains__(self, word: str) -> bool:
        return word.lower() in self.evidence

    def usage_up_to(self, word: str, level: str) -> float:
        return sum(self.usage[word.lower()][: NT2LEX_LEVELS.index(level) + 1])


def hardest(levels: list[str]) -> str:
    return max(levels, key=LEVELS.index)


def is_compound(graded: Graded) -> bool:
    return sum(len(part) >= MIN_PART for part in graded.parts) >= 2


def first_level(row: list[str], columns: list[tuple[str, int]], present) -> str | None:
    return next((level for level, column in columns if row[column] != ABSENT and present(row[column])), None)


def read_nt2lex(path: Path) -> NT2Lex:
    nt2lex = NT2Lex()
    with path.open(encoding="utf-8") as file:
        header = file.readline().rstrip("\n").split("\t")
        spread = [(level, header.index(f"D@{level}")) for level in NT2LEX_LEVELS]
        counts = [(level, header.index(f"F@{level}")) for level in NT2LEX_LEVELS]
        usage = [header.index(f"U@{level}") for level in NT2LEX_LEVELS]
        for line in file:
            row = line.rstrip("\n").split("\t")
            first_seen = first_level(row, counts, lambda value: int(value) > 0)
            if not first_seen:
                continue
            first_spread = first_level(row, spread, lambda value: float(value) > 0)
            evidence = Evidence(first_spread, True) if first_spread else Evidence(first_seen, False)
            word = row[0].lower()
            tag = ORDINAL_TAG if row[1].startswith(ORDINAL_TAG) else row[1].split("(")[0]
            by_tag = nt2lex.evidence.setdefault(word, {})
            if tag not in by_tag or evidence.key() < by_tag[tag].key():
                by_tag[tag] = evidence
            nt2lex.tags.setdefault(word, set()).add(row[1])
            totals = nt2lex.usage.setdefault(word, [0.0] * len(NT2LEX_LEVELS))
            for index, column in enumerate(usage):
                totals[index] += 0.0 if row[column] == ABSENT else float(row[column])
    return nt2lex


class Grader:
    def __init__(self, nt2lex: NT2Lex, wiktionary: dict[str, list[dict]], plural_of: dict[str, list[str]] = {}):
        self.nt2lex = nt2lex
        self.wiktionary = wiktionary
        self.plural_of = plural_of

    def evidence(self, word: str, pos: str | None = None) -> Evidence | None:
        by_tag = self.nt2lex.evidence.get(word.lower(), {})
        matching = [evidence for tag, evidence in by_tag.items() if tag == CGN_TAGS.get(pos)]
        others = [evidence for tag, evidence in by_tag.items() if tag != ORDINAL_TAG]
        return min(matching or others or by_tag.values(), key=Evidence.key, default=None)

    def ordinal(self, word: str) -> tuple[str, Evidence] | None:
        for ending in ORDINAL_ENDINGS:
            cardinal = word.lower().removesuffix(ending)
            if cardinal != word.lower() and (evidence := self.nt2lex.evidence.get(cardinal, {}).get(ORDINAL_TAG)):
                return cardinal, evidence
        return None

    def entries(self, word: str) -> list[dict]:
        return self.wiktionary.get(word, []) + (self.wiktionary.get(word.lower(), []) if word != word.lower() else [])

    def base_words(self, word: str) -> list[str]:
        return list(dict.fromkeys(
            target["word"] for entry in self.entries(word) for sense in entry.get("senses", []) for target in sense.get("form_of", [])
        ))

    def lemmas(self, word: str) -> list[str]:
        found, frontier = [], [word]
        for _ in range(LEMMA_STEPS):
            frontier = [lemma for item in frontier for lemma in self.base_words(item) if lemma != word and lemma not in found]
            found += frontier
        return list(dict.fromkeys(found))

    def plurals(self, word: str) -> list[str]:
        return [
            form["form"] for entry in self.entries(word) if entry.get("pos") == "noun"
            for form in entry.get("forms", []) if "plural" in form.get("tags", [])
        ]

    def plural_links(self, word: str) -> list[tuple[str, Evidence]]:
        linked = (*self.plurals(word), *self.plural_of.get(word.lower(), []))
        return [(other, evidence) for other in linked if (evidence := self.nt2lex.evidence.get(other.lower(), {}).get(CGN_TAGS["noun"]))]

    def listed_parts(self, word: str) -> list[str]:
        for entry in self.wiktionary.get(word, []):
            for template in entry.get("etymology_templates", []):
                if template["name"] not in PART_TEMPLATES:
                    continue
                args = template.get("args", {})
                parts = [args[key] for key in sorted((key for key in args if key.isdigit()), key=int)][1:]
                parts = [part for part in parts if part and not part.startswith("-") and not part.endswith("-")]
                if parts and word not in parts:
                    return parts
        return []

    def split(self, word: str) -> list[str]:
        word = word.translate(DIAERESIS)
        best: dict[int, list[str]] = {0: []}
        for end in range(MIN_PART, len(word) + 1):
            for start in range(end - MIN_PART + 1):
                if start not in best or end - start == len(word) or word[start:end] not in self.nt2lex:
                    continue
                for link in LINKS:
                    stop = end + len(link)
                    candidate = best[start] + [word[start:end]]
                    if word[end:stop] == link and (stop not in best or len(candidate) < len(best[stop])):
                        best[stop] = candidate
        parts = best.get(len(word), [])
        return parts if len(parts) > 1 and parts[-1].lower() not in SUFFIXES else []

    def token(self, token: str, pos: str | None = None, depth: int = 0) -> Graded | None:
        found = [(word, evidence) for word in (token, *self.lemmas(token)) if (evidence := self.evidence(word, pos))]
        found += self.plural_links(token)
        if ordinal := self.ordinal(token):
            found.insert(0, ordinal)
        if spread := next(((word, evidence) for word, evidence in found if evidence.spread), None):
            return self.graded(*spread)
        if depth == MAX_DEPTH:
            return self.graded(*min(found, key=lambda pair: pair[1].key())) if found else None
        if not found:
            return self.by_parts(token, depth, split=True)
        single = self.graded(*min(found, key=lambda pair: pair[1].key()))
        listed = self.by_parts(token, depth, split=False)
        if listed and is_compound(listed) and LEVELS.index(listed.level) < LEVELS.index(single.level):
            return listed
        return single

    def graded(self, word: str, evidence: Evidence) -> Graded:
        basis = Basis.TEXTBOOKS if evidence.spread else Basis.TEXTBOOK
        return Graded(evidence.level, basis, usage=self.nt2lex.usage_up_to(word, evidence.level))

    def by_parts(self, token: str, depth: int, split: bool) -> Graded | None:
        for word in (token, *self.lemmas(token)):
            parts = self.listed_parts(word) or (self.split(word) if split else [])
            graded = [self.token(part, depth=depth + 1) for part in parts]
            if parts and all(graded):
                return Graded(hardest([part.level for part in graded]), Basis.PARTS, tuple(parts))
        return None

    def grade(self, dutch: str, headwords: list[dict]) -> Graded | None:
        headword = next((headword for headword in headwords if headword.get("lemma")), None)
        if headword and " " not in headword["lemma"] + headword["word"]:
            if headword.get("pos") == "name":
                return Graded(NAME_LEVEL, Basis.NAME)
            for word in dict.fromkeys((headword["lemma"], headword["word"])):
                if graded := self.token(word, headword.get("pos")):
                    return graded
            return None
        text = max((headword["word"], headword["lemma"]), key=lambda text: text.count(" ")) if headword else dutch
        tokens = [token for token in TOKEN.findall(NOTE.sub(" ", ARTICLE.sub("", text))) if len(token) > 1]
        if len(tokens) == 1 and tokens[0][0].isupper():
            return Graded(NAME_LEVEL, Basis.NAME)
        graded = [self.token(token) for token in tokens]
        if tokens and all(graded):
            return Graded(hardest([part.level for part in graded]), Basis.PARTS, tuple(tokens))
        if any(token[0].isupper() for token in tokens):
            return Graded(NAME_LEVEL, Basis.NAME)
        return None


def lookup_words(lexicon: list[dict]) -> set[str]:
    words = set()
    for entry in lexicon:
        words |= set(TOKEN.findall(entry["dutch"]))
        for headword in entry.get("headwords", []):
            words |= {headword["word"], headword.get("lemma", headword["word"])}
            words |= set(TOKEN.findall(f'{headword["word"]} {headword.get("lemma", "")}'))
    return words | {word.lower() for word in words}


def frequency_key(dutch: str, headwords: list[dict]) -> str:
    headword = next((headword for headword in headwords if headword.get("lemma")), None)
    return ARTICLE.sub("", headword["lemma"] if headword else NOTE.sub(" ", dutch)).replace("|", "").strip()


def percentiles(values: dict[str, float]) -> dict[str, float]:
    ranked = sorted(values.values())
    return {key: bisect_left(ranked, value) / max(1, len(ranked) - 1) for key, value in values.items()}


def word_group(headwords: list[dict]) -> str:
    pos = next((headword["pos"] for headword in headwords if headword.get("pos")), None)
    return pos if pos in GROUPS else "other"


def assign_tiers(
    graded: dict[str, Graded],
    groups: dict[str, str],
    signals: list[dict[str, float]],
    shares: dict[str, tuple[float, float]] = {},
) -> dict[str, Tier]:
    tiers = {dutch: Tier.EXTENDED for dutch, item in graded.items() if item.basis == Basis.NAME}
    usage = {dutch: item.usage for dutch, item in graded.items() if item.usage is not None}
    ranked = defaultdict(list)
    for dutch, item in graded.items():
        if item.basis != Basis.NAME:
            ranked[item.level, groups[dutch]].append(dutch)
    for (level, _), words in ranked.items():
        ranks = [percentiles({dutch: signal[dutch] for dutch in words if dutch in signal}) for signal in (usage, *signals)]
        score = {dutch: mean(rank[dutch] for rank in ranks if dutch in rank) for dutch in words}
        essential, core = shares.get(level, (ESSENTIAL_SHARE, CORE_SHARE))
        for rank, dutch in enumerate(sorted(words, key=lambda dutch: (-score[dutch], dutch))):
            share = rank / len(words)
            tier = Tier.ESSENTIAL if share < essential else Tier.CORE if share < core else Tier.EXTENDED
            tiers[dutch] = max(tier, Tier.CORE) if graded[dutch].basis == Basis.TEXTBOOK else tier
    return tiers


def grade_all(lexicon: list[dict], grader: Grader, judged: dict[str, str]) -> tuple[dict[str, Graded], list[str]]:
    graded, ungraded, stale = {}, [], [dutch for dutch in judged if dutch not in {entry["dutch"] for entry in lexicon}]
    for entry in lexicon:
        found = grader.grade(entry["dutch"], entry.get("headwords", []))
        if found and entry["dutch"] in judged:
            stale.append(entry["dutch"])
        if found := found or (Graded(judged[entry["dutch"]], Basis.JUDGED) if entry["dutch"] in judged else None):
            graded[entry["dutch"]] = found
        else:
            ungraded.append(entry["dutch"])
    if stale:
        raise ValueError(f"Level overrides no longer needed or matching the word list: {', '.join(stale)}")
    return graded, ungraded


def plural_owners(path: Path, words: set[str]) -> dict[str, list[str]]:
    owners: dict[str, list[str]] = {}
    with path.open(encoding="utf-8") as file:
        for line in file:
            if '"plural"' not in line or '"pos": "noun"' not in line:
                continue
            entry = json.loads(line)
            for form in entry.get("forms", []):
                if "plural" in form.get("tags", []) and form["form"] in words and form["form"] != entry["word"]:
                    owners.setdefault(form["form"], []).append(entry["word"])
    return owners
