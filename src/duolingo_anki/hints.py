import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass

INFLECTIONS = (
    ({"participle", "past"}, "past participle"),
    ({"participle", "present"}, "present participle"),
    ({"past", "plural"}, "past, plural"),
    ({"past"}, "past"),
    ({"diminutive"}, "diminutive"),
    ({"attributive"}, "inflected"),
    ({"partitive"}, "inflected"),
    ({"comparative"}, "comparative"),
    ({"superlative"}, "superlative"),
    ({"plural"}, "plural"),
    ({"present"}, "present"),
)
LETTER_COUNT = re.compile(r"\d+ letters")
SHORT_CLUE = 2
SHORT_LABELS = {"past participle": "participle", "present participle": "participle"}
ARTICLE = re.compile(r"^(de/het|de|het) ")
PARENTHESES = re.compile(r"\([^)]*\)")
ALTERNATIVE = re.compile(r"[,;](?![^()]*\))")
LEADING_INDEFINITE = re.compile(r"^(?:a|an) ")
WORD_TYPE_MARKER = re.compile(r"^(the|to) ")
REFLEXIVE = "zich "
BOTH_ARTICLES = "de/het"
FORMAL = "formal"
INFORMAL = "informal"
LONG_WORD = 5
MIN_COUNTED = 4
INFINITIVE = "en"

Feature = Callable[["Note"], str | None]


@dataclass(frozen=True)
class Note:
    dutch: str
    display: str
    english: str
    headwords: list[dict]


def ordered_alternatives(note: Note) -> list[str]:
    parts = [LEADING_INDEFINITE.sub("", " ".join(part.split())) for part in ALTERNATIVE.split(note.english)]
    parts = [part for part in parts if part]
    marker = WORD_TYPE_MARKER.match(parts[0]) if parts else None
    return list(dict.fromkeys(part if not marker or WORD_TYPE_MARKER.match(part) else f"{marker.group(1)} {part}" for part in parts))


def alternatives(note: Note) -> set[str]:
    return set(ordered_alternatives(note))


def unmarked(alternative: str) -> str:
    return WORD_TYPE_MARKER.sub("", alternative)


def first_alternative(note: Note) -> str | None:
    return next(iter(ordered_alternatives(note)), None)


def folded(word: str) -> str:
    plain = "".join(character for character in unicodedata.normalize("NFKD", word.lower()) if character.isalpha())
    return plain.removesuffix("e")


def lemmas(note: Note) -> set[str]:
    return {(headword.get("lemma") or headword["word"]).lower() for headword in note.headwords}


def forms(note: Note) -> set[str]:
    return {form.lower() for headword in note.headwords for form in headword.get("forms", [])}


def same_word(note: Note, rival: Note) -> bool:
    return bool(
        lemmas(note) & lemmas(rival)
        or bare(note).lower() in forms(rival)
        or bare(rival).lower() in forms(note)
        or folded(bare(note)) == folded(bare(rival))
    )


def diminutive_of(note: Note, rival: Note) -> bool:
    return any((headword.get("noun") or {}).get("diminutive", "").lower() == bare(note).lower() for headword in rival.headwords)


def inflection(note: Note) -> str | None:
    if note.dutch.startswith(REFLEXIVE):
        return "reflexive"
    if len(note.headwords) != 1 or not note.headwords[0].get("inflection"):
        return None
    tags = set(note.headwords[0]["inflection"])
    return next((label for required, label in INFLECTIONS if required <= tags), "inflected")


def formal(note: Note) -> str | None:
    marked = any(headword.get("register") == FORMAL for headword in note.headwords)
    return FORMAL if marked and FORMAL not in note.english else None


def article(note: Note) -> str | None:
    match = ARTICLE.match(note.display)
    return f"{match.group(1)} …" if match and match.group(1) != BOTH_ARTICLES else None


def bare(note: Note) -> str:
    return PARENTHESES.sub("", ARTICLE.sub("", note.display)).replace("|", "").strip().strip("-")


def third(note: Note) -> int:
    return len(bare(note)) // 3


def last_resort(note: Note) -> int:
    return len(bare(note)) * 2 // 5 if len(bare(note)) >= LONG_WORD else third(note)


def with_article(note: Note, clue: str) -> str:
    match = ARTICLE.match(note.display)
    return f"{match.group(1)} {clue}" if match else clue


@dataclass(frozen=True)
class Clue:
    start: int = 0
    end: int = 0
    counted: bool = False

    @property
    def size(self) -> int:
        return self.start + self.end

    def letters(self, note: Note) -> tuple[str, str, int | None]:
        word = bare(note)
        return word[:self.start], word[len(word) - self.end:] if self.end else "", len(word) if self.counted else None

    def shown(self, note: Note) -> str:
        first, last, count = self.letters(note)
        text = with_article(note, f"{first}…{last}")
        return f"{text}, {count} letters" if count else text

    def tells_apart(self, note: Note, rival: Note) -> bool:
        return self.letters(note) != self.letters(rival)


def letter_count(note: Note) -> str:
    return f"{len(bare(note))} letters"


def letters(hint: str | None) -> str | None:
    return ARTICLE.sub("", hint) if hint else None


def sided(note: Note, sizes: range) -> list[Clue]:
    word = bare(note)
    return [
        clue for size in sizes for clue in (Clue(start=size), Clue(end=size))
        if not (clue.end and word.endswith(INFINITIVE) and INFINITIVE.endswith(word[-clue.end:]))
    ]


def label_tells_apart(feature: Feature, note: Note, rival: Note) -> bool:
    mine, theirs = feature(note), feature(rival)
    return bool(mine) and mine != theirs and (feature is not article or bool(theirs))


def telling_apart(note: Note, rivals: list[Note]) -> tuple[str | None, bool]:
    if not rivals:
        return None, True
    if all(label_tells_apart(formal, note, rival) for rival in rivals):
        return formal(note), True
    if all(label_tells_apart(article, note, rival) for rival in rivals):
        return article(note), True
    short = sided(note, range(1, min(2, third(note)) + 1))
    longer = sided(note, range(3, third(note) + 1))
    last = [*sided(note, range(third(note) + 1, last_resort(note) + 1)), *([Clue(1, 1)] if last_resort(note) >= 2 else [])]
    counted = [Clue(1, counted=True)] if len(bare(note)) >= MIN_COUNTED and " " not in bare(note) else []
    for clue in short:
        if all(clue.tells_apart(note, rival) for rival in rivals):
            return clue.shown(note), True
    if " " not in bare(note) and all(letter_count(note) != letter_count(rival) for rival in rivals):
        return letter_count(note), True
    for clue in [*longer, *last, *counted]:
        if all(clue.tells_apart(note, rival) for rival in rivals):
            return clue.shown(note), True
    allowed = [*short, *longer, *last]
    closest = [rival for rival in rivals if first_alternative(rival) == first_alternative(note)] or rivals
    fitting = [clue for clue in allowed if all(clue.tells_apart(note, rival) for rival in closest)]
    best = max(fitting, key=lambda clue: (sum(clue.tells_apart(note, rival) for rival in rivals), -allowed.index(clue)), default=None)
    return (best.shown(note), False) if best else (None, False)


def rivals_of(notes: list[Note], unrelated: set[frozenset[str]] = frozenset()) -> dict[str, list[Note]]:
    by_alternative = defaultdict(list)
    for note in notes:
        for alternative in alternatives(note):
            by_alternative[alternative].append(note)
    found = {}
    for note in notes:
        shared = [alternative for alternative in alternatives(note) if folded(unmarked(alternative)) != folded(bare(note))]
        candidates = {rival.display: rival for alternative in shared for rival in by_alternative[alternative]}
        found[note.dutch] = [
            rival for rival in candidates.values()
            if rival.display != note.display and frozenset((note.dutch, rival.dutch)) not in unrelated and (
                not same_word(note, rival)
                or {inflection(rival), inflection(note)} == {"reflexive", None}
                or diminutive_of(note, rival) or diminutive_of(rival, note)
            )
        ]
    return found


def to_tell_apart(note: Note, rivals: list[Note]) -> list[Note]:
    return [
        rival for rival in rivals
        if inflection(rival) == inflection(note) and not diminutive_of(note, rival) and not diminutive_of(rival, note)
    ]


def revealed(clue: str | None) -> int:
    return sum(character.isalpha() for character in LETTER_COUNT.sub("", letters(clue) or ""))


def chosen_clue(note: Note, rivals: list[Note]) -> tuple[str | None, bool]:
    informal = [rival for rival in rivals if not formal(rival)]
    if formal(note) or len(informal) == len(rivals):
        return telling_apart(note, rivals)
    clue, complete = telling_apart(note, rivals)
    if complete and revealed(clue) <= SHORT_CLUE:
        return clue, complete
    return telling_apart(note, informal) if informal else (INFORMAL, True)


def note_hints(
    notes: list[Note],
    references: list[Note] = (),
    published: dict[str, str] | None = None,
    unrelated: set[frozenset[str]] = frozenset(),
) -> dict[str, str]:
    rivals = rivals_of([*notes, *references], unrelated)
    chosen = {note.dutch: chosen_clue(note, to_tell_apart(note, rivals[note.dutch])) for note in notes}
    shown = {**(published or {}), **{dutch: clue for dutch, (clue, _) in chosen.items()}}
    hints = {}
    for note in notes:
        clue, complete = chosen[note.dutch]
        if clue and not complete and any(letters(shown.get(rival.dutch)) == letters(clue) for rival in rivals[note.dutch]):
            clue = None
        own = inflection(note)
        values = [SHORT_LABELS.get(own, own) if clue else own] if own and own != "reflexive" else []
        if own == "reflexive" and any(inflection(rival) != own for rival in rivals[note.dutch]):
            values.append(own)
        if not own and any(diminutive_of(note, rival) for rival in rivals[note.dutch]):
            values.append("diminutive")
        hints[note.dutch] = ", ".join([*values, *filter(None, [clue])])
    return hints
