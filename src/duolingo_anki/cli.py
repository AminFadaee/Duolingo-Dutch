import argparse
import json
import sys
from collections import defaultdict
from dataclasses import asdict, is_dataclass
from importlib.metadata import version
from pathlib import Path

DATA = Path("data")
CACHE = Path(".cache")
BUILD = Path("build")
WORD_OVERRIDES = "word_overrides.json"
SAMPLE = 30


def compact(value: object) -> object:
    if is_dataclass(value):
        value = asdict(value)
    if isinstance(value, dict):
        return {key: compact(item) for key, item in value.items() if item is not None and item != []}
    if isinstance(value, list):
        return [compact(item) for item in value]
    return value


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(compact(data), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_words(path: Path) -> list:
    from duolingo_anki.cards import corrected
    from duolingo_anki.scraper import Word

    words = json.loads(path.read_text(encoding="utf-8"))
    overrides = path.with_name(WORD_OVERRIDES)
    if overrides.exists():
        words = corrected(words, json.loads(overrides.read_text(encoding="utf-8")))
    return [Word(**word) for word in words]


def report(title: str, items: list) -> None:
    print(f"{title}: {len(items)}", file=sys.stderr)
    for item in items:
        print(f"  {item}", file=sys.stderr)


def run_scrape(args: argparse.Namespace) -> None:
    from duolingo_anki.scraper import scrape

    write_json(args.output, scrape())


def run_collect(args: argparse.Namespace) -> None:
    from wordfreq import zipf_frequency

    from duolingo_anki.collect import Collector, card_words, collect, covered_words, gloss_by_machine, gloss_by_usage, parse_line, references, spellings
    from duolingo_anki.decks import Deck
    from duolingo_anki.levels import NT2LEX_URL, plural_owners, read_nt2lex
    from duolingo_anki.lexicon import WIKTIONARY_URL, load_entries
    from duolingo_anki.sources import download
    from duolingo_anki.tatoeba import URLS as TATOEBA_URLS
    from duolingo_anki.tatoeba import Files, Tatoeba
    from duolingo_anki.translation import Translator

    deck = Deck.load(args.data_dir)
    lists = [(source, (args.data_dir / source.file).read_text(encoding="utf-8").splitlines()) for source in deck.lists]
    nt2lex = read_nt2lex(download(NT2LEX_URL, args.cache_dir).path)
    wiktionary_path = download(WIKTIONARY_URL, args.cache_dir).path
    complements = [json.loads((path / "lexicon.json").read_text(encoding="utf-8"))["entries"] for path in deck.complements]
    covered, covered_nouns = covered_words(complements), covered_words(complements, "noun")
    wanted = {spelling for word in nt2lex.evidence for spelling in spellings(word)}
    wanted |= {spelling for _, lines in lists for parsed in map(parse_line, lines) if parsed for spelling in spellings(parsed[0])}
    wiktionary = load_entries(wiktionary_path, wanted)
    referred = {spelling for entries in wiktionary.values() for entry in entries for word in references(entry) for spelling in spellings(word)}
    wiktionary.update(load_entries(wiktionary_path, referred - wiktionary.keys()))
    collector = Collector(
        nt2lex,
        wiktionary,
        covered,
        covered_nouns,
        plural_owners(wiktionary_path, covered_nouns),
        lambda word: zipf_frequency(word, "nl"),
        card_words(complements),
    )
    collection = collect(collector, lists, deck.nt2lex)
    gloss_by_usage(collection, Tatoeba(Files(*(download(url, args.cache_dir).path for url in TATOEBA_URLS))))
    gloss_by_machine(collection, Translator().translate)
    write_json(args.output, [{"dutch": word.dutch, "translation": word.translation, "tag": word.tag} for word in collection.words])
    for reason, words in collection.skipped.items():
        print(f"Skipped, {reason}: {len(words)}", file=sys.stderr)
        print(f"  {', '.join(words[:SAMPLE])}{', …' if len(words) > SAMPLE else ''}", file=sys.stderr)
    print(f"Collected {len(collection.words)} words", file=sys.stderr)


def run_lexicon(args: argparse.Namespace) -> None:
    from duolingo_anki.lexicon import WIKTIONARY_URL, build_lexicon
    from duolingo_anki.senses import order_senses, split_candidates, taught_sense_report
    from duolingo_anki.sources import download
    from duolingo_anki.tatoeba import URLS as TATOEBA_URLS
    from duolingo_anki.tatoeba import Files, Tatoeba

    source = download(WIKTIONARY_URL, args.cache_dir)
    words = read_words(args.words)
    lexicon = build_lexicon(words, source.path)
    glosses = defaultdict(list)
    for word in words:
        glosses[word.dutch].append(word.translation)
    tatoeba = [download(url, args.cache_dir) for url in TATOEBA_URLS]
    entries = order_senses(lexicon.entries, Tatoeba(Files(*(item.path for item in tatoeba))), glosses)
    write_json(args.output, {
        "sources": {
            "wiktionary": {"url": source.url, "last_modified": source.last_modified},
            "tatoeba": [{"url": item.url, "last_modified": item.last_modified} for item in tatoeba],
        },
        "entries": entries,
    })
    unmatched, secondary = taught_sense_report(entries, glosses)
    report("Not in Wiktionary", lexicon.missing)
    report("Chosen entry shares no meaning with the translation", lexicon.unmatched_meaning)
    report("Article differs from Wiktionary", [f"{dutch} (Wiktionary: {article})" for dutch, article in lexicon.article_conflicts])
    report("Duolingo's meaning is none of the common senses", unmatched)
    report("Duolingo teaches a less common sense", secondary)
    report("Senses unrelated enough to split into separate notes", split_candidates(entries, glosses))


def run_sentences(args: argparse.Namespace) -> None:
    from duolingo_anki.cards import article_twins
    from duolingo_anki.deck import entries as deck_entries
    from duolingo_anki.decks import Deck
    from duolingo_anki.english import Meaning
    from duolingo_anki.opus import CORPORA, latest_url
    from duolingo_anki.sentences import find_examples
    from duolingo_anki.sources import download
    from duolingo_anki.tatoeba import URLS as TATOEBA_URLS
    from duolingo_anki.tatoeba import Files, Tatoeba
    from duolingo_anki.translation import MODEL, REVISION, Translator
    from duolingo_anki.wikis import Wikis

    translations = defaultdict(list)
    for word in read_words(args.words):
        translations[word.dutch].append(word.translation)
    twins = article_twins(translations)
    lexicon = [entry for entry in json.loads(args.lexicon.read_text(encoding="utf-8"))["entries"] if entry["dutch"] not in twins]
    meanings = {dutch: Meaning.of(texts) for dutch, texts in translations.items()}
    positions = {dutch: entry.position for dutch, entry in deck_entries([asdict(word) for word in read_words(args.words)]).items()}
    downloads = [download(url, args.cache_dir) for url in TATOEBA_URLS]
    corpora = {name: download(latest_url(name), args.cache_dir, f"opus-{name}-en-nl.zip") for name in CORPORA}
    examples = find_examples(
        lexicon,
        meanings,
        positions,
        Tatoeba(Files(*(item.path for item in downloads))),
        {name: item.path for name, item in corpora.items()},
        Wikis(),
        Translator(),
        json.loads(args.overrides.read_text(encoding="utf-8")) if args.overrides.exists() else {},
        [entry for path in Deck.load(args.data_dir).complements for entry in json.loads((path / "lexicon.json").read_text(encoding="utf-8"))["entries"]],
    )
    write_json(args.output, {
        "sources": {
            "tatoeba": [{"url": item.url, "last_modified": item.last_modified} for item in downloads],
            "opus": [
                {"corpus": name, "url": item.url, "license": CORPORA[name], "last_modified": item.last_modified}
                for name, item in corpora.items()
            ],
            "wikis": {"nl.wiktionary.org": "CC-BY-SA 4.0", "nl.wikipedia.org": "CC-BY-SA 4.0"},
            "translation": {"model": MODEL, "revision": REVISION, "license": "Apache-2.0"},
        },
        "entries": [{"dutch": entry["dutch"], "example": examples.get(entry["dutch"])} for entry in lexicon],
    })
    report("Merged into their article form", [f"{bare} -> {dutch}" for bare, dutch in twins.items()])
    report("Without an example sentence", [entry["dutch"] for entry in lexicon if entry["dutch"] not in examples])
    report("Translation does not carry the meaning", [
        f"{dutch} ({'; '.join(translations[dutch])}): {example.translation}"
        for dutch, example in examples.items()
        if not meanings[dutch].carried_by(example.translation)
    ])
    sharing = defaultdict(list)
    for dutch, example in examples.items():
        sharing[example.text].append(dutch)
    report("Sentence shared by several words", [f"{', '.join(words)}: {text}" for text, words in sharing.items() if len(words) > 1])


def run_levels(args: argparse.Namespace) -> None:
    from wordfreq import zipf_frequency

    from duolingo_anki.levels import (
        LEMMA_STEPS, NT2LEX_URL, SHARES, Grader, assign_tiers, frequency_key, grade_all, lookup_words, plural_owners, read_nt2lex, word_group,
    )
    from duolingo_anki.lexicon import WIKTIONARY_URL, load_entries
    from duolingo_anki.sources import download

    lexicon = json.loads(args.lexicon.read_text(encoding="utf-8"))["entries"]
    nt2lex_source, wiktionary_source = download(NT2LEX_URL, args.cache_dir), download(WIKTIONARY_URL, args.cache_dir)
    wiktionary = load_entries(wiktionary_source.path, lookup_words(lexicon))
    words = lookup_words(lexicon)
    grader = Grader(read_nt2lex(nt2lex_source.path), wiktionary, plural_owners(wiktionary_source.path, words))
    for _ in range(LEMMA_STEPS):
        related = {word for key in list(wiktionary) for word in grader.base_words(key) + grader.listed_parts(key)}
        wiktionary.update(load_entries(wiktionary_source.path, related - wiktionary.keys()))
    overrides = args.words.with_name(WORD_OVERRIDES)
    judged = json.loads(overrides.read_text(encoding="utf-8")).get("levels", {}) if overrides.exists() else {}
    graded, ungraded = grade_all(lexicon, grader, judged)
    frequency = {entry["dutch"]: zipf_frequency(frequency_key(entry["dutch"], entry.get("headwords", [])), "nl") for entry in lexicon}
    course = {}
    for word in read_words(args.words):
        course.setdefault(word.dutch, -len(course))
    groups = {entry["dutch"]: word_group(entry.get("headwords", [])) for entry in lexicon}
    tiers = assign_tiers(graded, groups, [frequency, course], SHARES)
    write_json(args.output, {
        "sources": {
            "nt2lex": {"url": nt2lex_source.url, "last_modified": nt2lex_source.last_modified, "license": "CC BY-NC-SA 4.0"},
            "wiktionary": {"url": wiktionary_source.url, "last_modified": wiktionary_source.last_modified},
            "wordfreq": {"version": version("wordfreq"), "license": "CC BY-SA 4.0"},
        },
        "entries": [
            {
                "dutch": dutch, "level": item.level, "tier": tiers[dutch].label, "basis": item.basis, "parts": list(item.parts),
                "frequency": round(frequency[dutch], 2),
            }
            for dutch, item in graded.items()
        ],
    })
    report("Without a level", ungraded)


def run_audio(args: argparse.Namespace) -> None:
    from duolingo_anki.audio import MODEL as TTS_MODEL
    from duolingo_anki.audio import VOICES, Speaker, build_audio
    from duolingo_anki.cards import display_text

    entries = json.loads(args.sentences.read_text(encoding="utf-8"))["entries"]
    lexicon = {entry["dutch"]: entry.get("headwords", []) for entry in json.loads(args.lexicon.read_text(encoding="utf-8"))["entries"]}
    displayed = {entry["dutch"]: display_text(entry["dutch"], lexicon[entry["dutch"]]) for entry in entries}
    speaker = Speaker()
    write_json(args.output, {
        "sources": {"tts": {"engine": speaker.name, "model": TTS_MODEL, "voices": list(VOICES), "license": "OpenRAIL-M"}},
        "entries": build_audio(entries, displayed, args.audio_dir, speaker),
    })


def run_deck(args: argparse.Namespace) -> None:
    from duolingo_anki.deck import build_deck

    built = build_deck(args.data_dir, args.build_dir, args.output)
    report("Removed since the last build", built.removed)
    print(f"Wrote {built.notes} notes to {built.output}", file=sys.stderr)


COMMANDS = {
    "scrape": ("scrape vocabulary from the Duolingo wiki", run_scrape, {"output": "words.json"}),
    "collect": ("collect a custom deck's words from its sources", run_collect, {"output": "words.json"}),
    "lexicon": ("look up forms and base words in Wiktionary", run_lexicon, {"words": "words.json", "output": "lexicon.json"}),
    "sentences": (
        "pick example sentences from Tatoeba, OPUS and Dutch wikis",
        run_sentences,
        {"words": "words.json", "lexicon": "lexicon.json", "output": "sentences.json", "overrides": "sentence_overrides.json"},
    ),
    "levels": (
        "grade each word with a CEFR level and a study tier",
        run_levels,
        {"words": "words.json", "lexicon": "lexicon.json", "output": "levels.json"},
    ),
    "audio": (
        "speak each word and its example sentence with Supertonic",
        run_audio,
        {"sentences": "sentences.json", "lexicon": "lexicon.json", "output": "audio.json", "audio_dir": "audio"},
    ),
    "deck": ("build the Anki package from the committed data", run_deck, {}),
}


def main() -> None:
    parser = argparse.ArgumentParser(prog="duolingo-anki")
    commands = parser.add_subparsers(required=True)
    for name, (help_text, run, files) in COMMANDS.items():
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--data-dir", type=Path, default=DATA, help="the deck's data folder, with its deck.json")
        for option, file in files.items():
            command.add_argument(f"--{option.replace('_', '-')}", type=Path, help=f"default: <data-dir>/{file}")
        command.add_argument("--cache-dir", type=Path, default=CACHE)
        if name == "deck":
            command.add_argument("--build-dir", type=Path, default=BUILD)
            command.add_argument("--output", type=Path, help="default: <build-dir>/<package from deck.json>")
        command.set_defaults(run=run, files=files)

    args = parser.parse_args()
    for option, file in args.files.items():
        if getattr(args, option) is None:
            setattr(args, option, args.data_dir / file)
    args.run(args)
