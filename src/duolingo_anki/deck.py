import html
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import genanki

from duolingo_anki.cards import (
    article_twins,
    corrected,
    display_text,
    distinct_glosses,
    english_text,
    forms_html,
    highlight,
    listenable,
    pinned,
    merged_translations,
    sound_alikes,
    spoken_text,
    typed_text,
    word_tags,
)
from duolingo_anki.decks import Deck, Order, stable_id
from duolingo_anki.guids import check_keys, note_guid
from duolingo_anki.hints import Note, note_hints
from duolingo_anki.levels import study_order
from duolingo_anki.senses import other_meanings

FIELDS = (
    "Id",
    "Dutch",
    "English",
    "Forms",
    "WordAudio",
    "Sentence",
    "SentenceTranslation",
    "SentenceAudio",
    "Source",
    "TypeAnswer",
    "Hint",
    "OtherMeanings",
    "Listen",
    "ListenHint",
    "Level",
)
SOURCE_NAMES = {
    "tatoeba": "Tatoeba",
    "opus/wikimedia": "Wikimedia (OPUS)",
    "opus/GlobalVoices": "Global Voices (OPUS)",
    "nl.wiktionary": "Wiktionary",
    "nl.wikipedia": "Wikipedia",
    "deck": "Written for this deck",
}

SENTENCE_PLAYER = (
    '<button class="play" onclick="var a = this.nextElementSibling; a.currentTime = 0; a.play()">▶</button>'
    "{{SentenceAudio}}"
)
SENTENCE_LINE = f'{{{{#Sentence}}}}<div class="sentence">{SENTENCE_PLAYER}<span>{{{{Sentence}}}}</span></div>{{{{/Sentence}}}}'
SENTENCE_DETAILS = (
    '{{#Sentence}}<div class="translation">{{SentenceTranslation}}</div><div class="source">{{Source}}</div>{{/Sentence}}'
)
SENTENCE = f"{SENTENCE_LINE}{SENTENCE_DETAILS}"
DUTCH = '<div class="dutch">{{Dutch}}</div>'
ENGLISH = '<div class="english">{{English}}</div>'
ALSO = '{{#OtherMeanings}}<div class="also">also: {{OtherMeanings}}</div>{{/OtherMeanings}}'
LISTEN_HINT = '{{#ListenHint}}<div class="cue">{{ListenHint}}</div>{{/ListenHint}}'
HINT = '{{#Hint}}<div class="cue">{{Hint}}</div>{{/Hint}}'
FORMS = '{{#Forms}}<div class="forms">{{Forms}}</div>{{/Forms}}'
DIVIDER = '<hr id="answer">'
LEVEL = '{{#Level}}<div class="level">{{Level}}</div>{{/Level}}'
TYPE_ANSWER = '{{#TypeAnswer}}<div class="typed">{{type:TypeAnswer}}</div>{{/TypeAnswer}}'


@dataclass(frozen=True)
class Template:
    name: str
    front: str
    back: str

    def as_genanki(self) -> dict:
        return {"name": self.name, "qfmt": self.front, "afmt": self.back}


TEMPLATES = (
    Template(
        "Dutch to English",
        f"{LEVEL}{DUTCH}{{{{WordAudio}}}}{SENTENCE_LINE}",
        f"{{{{FrontSide}}}}{DIVIDER}{ENGLISH}{ALSO}{FORMS}{SENTENCE_DETAILS}",
    ),
    Template(
        "English to Dutch",
        f"{LEVEL}{ENGLISH}{HINT}{TYPE_ANSWER}",
        f"{{{{FrontSide}}}}{DIVIDER}{DUTCH}{{{{WordAudio}}}}{ALSO}{FORMS}{SENTENCE}",
    ),
    Template(
        "Listening",
        f'{{{{#Listen}}}}{LEVEL}<div class="prompt">Listen</div>{{{{WordAudio}}}}{LISTEN_HINT}{TYPE_ANSWER}'
        f'{{{{#Sentence}}}}<div class="hint">{SENTENCE_PLAYER} sentence</div>{{{{/Sentence}}}}{{{{/Listen}}}}',
        f"{{{{FrontSide}}}}{DIVIDER}{DUTCH}{ENGLISH}{ALSO}{FORMS}{SENTENCE}",
    ),
)

CSS = """
.card {
  --text: #1d1d1f; --muted: #8a8a8e; --accent: #0a66c2; --line: #d8d8dd; --soft: #505055; --background: #fdfdfd;
  font-family: -apple-system, "Segoe UI", Roboto, sans-serif; text-align: center;
  color: var(--text); background: var(--background); padding: 12px 8px;
}
.nightMode.card, .night_mode .card, .card.night_mode {
  --text: #e8e8ea; --muted: #9a9aa0; --accent: #6cb2ff; --line: #3a3a3f; --soft: #bdbdc2; --background: #1e1e20;
}
.dutch { font-size: 32px; font-weight: 600; }
.english { font-size: 26px; color: var(--accent); font-weight: 600; margin: 6px 0; }
.also { font-size: 15px; color: var(--soft); margin: 2px auto 0; max-width: 32em; }
.cue { font-size: 16px; color: var(--muted); margin-top: 2px; }
.forms { font-size: 16px; color: var(--soft); margin-top: 6px; }
.level { font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); margin-bottom: 10px; }
.prompt { font-size: 14px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); margin-bottom: 8px; }
hr#answer { border: none; border-top: 1px solid var(--line); width: min(60%, 360px); margin: 16px auto; }
.sentence { font-size: 20px; margin: 22px auto 4px; max-width: 32em; line-height: 1.45; }
.sentence b { color: var(--accent); }
.translation { font-size: 16px; color: var(--soft); max-width: 32em; margin: 0 auto; }
.english + .translation, .forms + .translation { margin-top: 22px; }
.source { font-size: 12px; color: var(--muted); margin-top: 14px; }
.source a { color: var(--muted); }
.hint { font-size: 14px; color: var(--muted); margin-top: 18px; }
.typed { margin-top: 16px; }
input#typeans {
  width: min(90%, 420px); font-size: 22px; padding: 6px 10px; text-align: center;
  border: 1px solid var(--line); border-radius: 8px; background: transparent; color: var(--text);
}
code#typeans { font-family: inherit; font-size: 22px; }
button.play {
  font-size: 14px; line-height: 1; padding: 6px 9px; margin-right: 8px; border-radius: 50%;
  border: 1px solid var(--line); background: transparent; color: var(--accent); cursor: pointer; vertical-align: 2px;
}
"""


def level_text(level: dict | None) -> str:
    return f"{level['level']} · {level['tier']}" if level else ""


def description(deck: Deck) -> str:
    paragraphs = [f"<p>{paragraph}</p>" for paragraph in deck.description]
    built = f"Built {date.today().isoformat()}."
    if deck.repository:
        link = f'<a href="{deck.repository}">{deck.repository.removeprefix("https://")}</a>'
        paragraphs.append(f"<p>Source code, data and new releases: {link}.\n{built}</p>")
    else:
        paragraphs.append(f"<p>{built}</p>")
    return "\n" + "\n".join(paragraphs) + "\n"


def source_html(example: dict) -> str:
    name = html.escape(SOURCE_NAMES.get(example["source"], example["source"]))
    label = f'<a href="{html.escape(example["url"])}">{name}</a>' if example.get("url") else name
    if example.get("translated_by"):
        label += " · machine translation"
    if example.get("written") == "translation":
        label += " · translation written for this deck"
    return label


class MissingMediaError(FileNotFoundError):
    pass


class MediaLibrary:
    def __init__(self, audio_dir: Path, build_dir: Path, prefix: str):
        self.audio_dir = audio_dir
        self.build_dir = build_dir
        self.prefix = prefix
        self.files: set[str] = set()
        self.missing: list[Path] = []

    def copy(self, file: str, name: str) -> str:
        source = self.audio_dir / file
        if not source.exists():
            self.missing.append(source)
            return ""
        target = self.build_dir / name
        if not target.exists():
            self.build_dir.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        self.files.add(str(target))
        return name

    def sound(self, clip: dict | None) -> str:
        return f"[sound:{name}]" if clip and (name := self.copy(clip["file"], f"{self.prefix}-{clip['file']}")) else ""

    def player(self, clip: dict) -> str:
        name = self.copy(clip["file"], f"_{self.prefix}-{clip['file']}")
        return f'<audio src="{name}" preload="none"></audio>' if name else ""


@dataclass(frozen=True)
class Entry:
    dutch: str
    translations: list[str]
    skills: list[str]
    position: int


def entries(words: list[dict]) -> dict[str, Entry]:
    translations, skills, positions = defaultdict(list), defaultdict(list), {}
    for word in words:
        positions.setdefault(word["dutch"], len(positions))
        translations[word["dutch"]].append(word["translation"])
        skills[word["dutch"]].append(word["tag"])
    twins = article_twins(translations)
    folded = defaultdict(list)
    for bare, dutch in twins.items():
        folded[dutch].append(bare)
    result = {}
    for dutch, position in positions.items():
        if dutch in twins:
            continue
        glosses, tags, first = list(dict.fromkeys(translations[dutch])), skills[dutch], position
        for bare in folded[dutch]:
            glosses = merged_translations(glosses, translations[bare])
            tags = tags + skills[bare]
            first = min(first, positions[bare])
        result[dutch] = Entry(dutch, distinct_glosses(glosses), list(dict.fromkeys(tags)), first)
    return result


NOTE_KEYS = "note_keys.json"
GUID_ALIASES = "guid_aliases.json"
WORD_OVERRIDES = "word_overrides.json"
EMPTY_OVERRIDES = {"glosses": {}, "articles": {}, "removed": [], "levels": {}, "other_meanings": {}, "hints": {}, "unrelated": []}
MEANINGS_SEPARATOR = "; "


def corrected_meanings(meanings: dict[str, list[str]], overrides: dict[str, dict[str, str]]) -> dict[str, list[str]]:
    stale = [
        f"{dutch}: {wrong}" for dutch, fixes in overrides.items() for wrong in fixes
        if MEANINGS_SEPARATOR.join(meanings.get(dutch, [])) != wrong
    ]
    if stale:
        raise ValueError(f"Other meaning overrides no longer match the deck: {', '.join(stale)}")
    return {
        dutch: [meaning for meaning in fixes[MEANINGS_SEPARATOR.join(found)].split(MEANINGS_SEPARATOR) if meaning]
        if (fixes := overrides.get(dutch)) else found
        for dutch, found in meanings.items()
    }


def corrected_hints(hints: dict[str, str], overrides: dict[str, dict[str, str]]) -> dict[str, str]:
    stale = [f"{dutch}: {wrong!r}" for dutch, fixes in overrides.items() for wrong in fixes if hints.get(dutch) != wrong]
    if stale:
        raise ValueError(f"Hint overrides no longer match the deck: {', '.join(stale)}")
    return {dutch: overrides.get(dutch, {}).get(hint, hint) for dutch, hint in hints.items()}


@dataclass(frozen=True)
class Built:
    notes: int
    removed: list[str]
    output: Path


def read_data(data_dir: Path, name: str, default: object = None) -> object:
    path = data_dir / name
    if default is not None and not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class DeckData:
    overrides: dict
    words: dict[str, Entry]
    items: list[dict]
    lexicon: dict[str, list[dict]]

    @classmethod
    def load(cls, data_dir: Path) -> "DeckData":
        overrides = {**EMPTY_OVERRIDES, **read_data(data_dir, WORD_OVERRIDES, {})}
        lexicon = {entry["dutch"]: entry.get("headwords", []) for entry in read_data(data_dir, "lexicon.json")["entries"]}
        return cls(
            overrides,
            entries(corrected(read_data(data_dir, "words.json"), overrides)),
            read_data(data_dir, "sentences.json")["entries"],
            pinned(lexicon, overrides["articles"]),
        )

    def hint_notes(self) -> list[Note]:
        return [self.hint_note(item["dutch"]) for item in self.items]

    def hint_note(self, dutch: str) -> Note:
        headwords = self.lexicon[dutch]
        return Note(dutch, display_text(dutch, headwords), english_text(dutch, headwords, self.words[dutch].translations), headwords)


def deck_hints(config: Deck, data: DeckData) -> dict[str, str]:
    published = {dutch: hint for path in config.complements for dutch, hint in deck_hints(Deck.load(path), DeckData.load(path)).items()}
    references = [note for path in config.complements for note in DeckData.load(path).hint_notes()]
    notes = data.hint_notes()
    unrelated = {frozenset(pair) for pair in data.overrides["unrelated"]}
    known = {note.dutch for note in [*notes, *references]}
    if stale := [" / ".join(pair) for pair in unrelated if not pair <= known]:
        raise ValueError(f"Unrelated pairs name words no longer in the decks: {', '.join(stale)}")
    return corrected_hints(note_hints(notes, references, published, unrelated), data.overrides["hints"])


def build_deck(data_dir: Path, build_dir: Path, output: Path | None = None) -> Built:
    config = Deck.load(data_dir)
    read = lambda name, default=None: read_data(data_dir, name, default)
    data = DeckData.load(data_dir)
    overrides, words, items, lexicon = data.overrides, data.words, data.items, data.lexicon
    keys = {item["dutch"]: words[item["dutch"]].skills for item in items}
    aliases = read(GUID_ALIASES, {})
    changes = check_keys(read(NOTE_KEYS) if (data_dir / NOTE_KEYS).exists() else keys, keys, aliases)
    audio = {entry["dutch"]: entry for entry in read("audio.json")["entries"]}
    levels = {entry["dutch"]: entry for entry in read("levels.json")["entries"]}
    media = MediaLibrary(data_dir / "audio", build_dir / "media", config.media_prefix)
    model = genanki.Model(
        config.model_id,
        config.name,
        fields=[{"name": field} for field in FIELDS],
        templates=[template.as_genanki() for template in TEMPLATES],
        css=CSS,
        sort_field_index=1,
    )
    deck = genanki.Deck(stable_id(config.name), config.name, description(config))
    examples = sorted(items, key=lambda entry: words[entry["dutch"]].position)
    due = {item["dutch"]: words[item["dutch"]].position for item in examples}
    if config.order == Order.LEVELS:
        examples = sorted(examples, key=lambda entry: study_order(entry["dutch"], levels))
        due = {item["dutch"]: position for position, item in enumerate(examples)}
    hints = deck_hints(config, data)
    meanings = corrected_meanings(
        {item["dutch"]: other_meanings(lexicon[item["dutch"]], words[item["dutch"]].translations) for item in examples},
        overrides["other_meanings"],
    )
    alike = sound_alikes({
        item["dutch"]: text for item in examples if (text := spoken_text(display_text(item["dutch"], lexicon[item["dutch"]])))
    })
    for item in examples:
        entry, example, headwords, clips = words[item["dutch"]], item.get("example"), lexicon[item["dutch"]], audio[item["dutch"]]
        word_audio = media.sound(clips.get("word"))
        values = {
            "Id": entry.dutch,
            "Dutch": html.escape(display_text(entry.dutch, headwords)),
            "English": html.escape(english_text(entry.dutch, headwords, entry.translations)),
            "Forms": forms_html(headwords),
            "WordAudio": word_audio,
            "Sentence": highlight(example["text"], example["match"]) if example else "",
            "SentenceTranslation": html.escape(example["translation"]) if example else "",
            "SentenceAudio": media.player(clips["sentence"]) if example else "",
            "Source": source_html(example) if example else "",
            "TypeAnswer": html.escape(typed_text(display_text(entry.dutch, headwords)) or ""),
            "Hint": html.escape(hints[entry.dutch]),
            "OtherMeanings": html.escape(MEANINGS_SEPARATOR.join(meanings[entry.dutch])),
            "Listen": "1" if word_audio and listenable(headwords) else "",
            "ListenHint": html.escape(english_text(entry.dutch, headwords, entry.translations)) if entry.dutch in alike else "",
            "Level": level_text(levels.get(entry.dutch)),
        }
        tags = word_tags(config.tag_prefix, entry.skills, headwords, bool(example and example.get("translated_by")), levels.get(entry.dutch))
        deck.add_note(genanki.Note(
            model=model,
            fields=[values[field] for field in FIELDS],
            tags=tags,
            guid=note_guid(entry.dutch, aliases, config.guid_namespace),
            due=due[entry.dutch],
        ))
    if media.missing:
        raise MissingMediaError(f"{len(media.missing)} audio files are missing, e.g. {media.missing[0]}")
    output = output or build_dir / config.package
    output.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck, media_files=sorted(media.files)).write_to_file(str(output))
    (data_dir / NOTE_KEYS).write_text(json.dumps(dict(sorted(keys.items())), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return Built(len(deck.notes), changes.removed, output)
