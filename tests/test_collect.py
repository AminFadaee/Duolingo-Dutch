import json

import pytest

from duolingo_anki.collect import Candidate, Collector, Skip, card_words, collect, covered_words, gloss_by_machine, parse_line, short_gloss
from duolingo_anki.decks import Deck, ListSource, NT2LexSource, stable_id
from duolingo_anki.levels import Evidence, NT2Lex

FREQUENCY = {"ochtend": 4.8, "kruik": 2.1, "opbellen": 2.7, "opgebeld": 3.4, "bak": 4.0, "keus": 4.0, "daarna": 5.0}


def nt2lex(words: dict[str, tuple[str, str, bool]]) -> NT2Lex:
    return NT2Lex(
        evidence={word: {tag.split("(")[0]: Evidence(level, spread)} for word, (tag, level, spread) in words.items()},
        tags={word: {tag} for word, (tag, _, _) in words.items()},
    )


def noun(word: str, gloss: str, plural: str, gender: str = "m") -> dict:
    return {
        "word": word, "pos": "noun", "head_templates": [{"name": "nl-noun", "args": {"1": gender}}],
        "forms": [{"form": plural, "tags": ["plural"]}], "senses": [{"glosses": [gloss]}],
    }


WIKTIONARY = {
    "ochtend": [noun("ochtend", "morning", "ochtenden")],
    "kruik": [noun("kruik", "jug", "kruiken", "f")],
    "opbellen": [{"word": "opbellen", "pos": "verb", "forms": [{"form": "opgebeld"}, {"form": "belde op"}], "senses": [{"glosses": ["to call up, to phone"]}]}],
    "bak": [
        noun("bak", "container", "bakken"),
        {"word": "bak", "pos": "verb", "senses": [{"form_of": [{"word": "bakken"}], "glosses": ["inflection of bakken"]}]},
    ],
    "jongens": [{"word": "jongens", "pos": "noun", "senses": [{"form_of": [{"word": "jongen"}], "glosses": ["plural of jongen"]}]}],
    "keus": [{"word": "keus", "pos": "noun", "head_templates": [{"name": "nl-noun", "args": {"1": "f"}}], "senses": [{"alt_of": [{"word": "keuze"}], "glosses": ["alternative form of keuze"]}]}],
    "keuze": [noun("keuze", "choice", "keuzes", "f")],
    "vallen": [{"word": "vallen", "pos": "verb", "senses": [{"glosses": ["to fall"]}]}],
    "daarna": [{"word": "daarna", "pos": "adv", "senses": [{
        "form_of": [{"word": "na"}], "tags": ["pronominal"], "glosses": ["pronominal adverb form of na + dat; thereafter, afterwards"],
    }]}],
}
MAIN_DECK = [[
    {"dutch": "de jongen", "headwords": [{"word": "jongen", "lemma": "jongen", "pos": "noun"}]},
    {"dutch": "bakken", "headwords": [{"word": "bakken", "lemma": "bakken", "pos": "verb"}]},
    {"dutch": "gevallen", "headwords": [{"word": "gevallen", "lemma": "vallen", "pos": "verb"}]},
]]


def collector(words: dict[str, tuple[str, str, bool]]) -> Collector:
    return Collector(
        nt2lex(words), WIKTIONARY, covered_words(MAIN_DECK), covered_words(MAIN_DECK, "noun"), {}, lambda word: FREQUENCY.get(word, 0.0),
        card_words(MAIN_DECK),
    )


def test_nt2lex_words_need_two_texts_a_meaning_and_enough_use():
    words = {
        "ochtend": ("N(soort)", "A1", True), "kruik": ("N(soort)", "A2", True), "jongens": ("N(soort)", "A1", True),
        "zesde": ("TW(rang)", "A2", True), "mee": ("VZ(fin)", "A1", True), "opbellen": ("WW()", "A2", True),
        "bak": ("N(soort)", "A2", True), "ooit": ("BW()", "A2", False),
    }
    collection = collect(collector(words), [], NT2LexSource(min_zipf=3.0))
    assert [word.dutch for word in collection.words] == ["de ochtend", "de bak", "opbellen"]
    assert collection.skipped[Skip.RARE] == ["kruik"]
    assert collection.skipped[Skip.FORM_OF_OTHER_DECK] == ["jongens"]


def test_listed_words_keep_their_gloss_and_skip_only_cards_other_decks_have():
    lines = ["# my words", "ochtend = early morning", "keus", "de jongen", "daarna", "ochtend", "gezellig = cosy", "de rotonde", "vallen"]
    collection = collect(collector({}), [(ListSource("words.txt", tag="Mine"), lines)], None)
    gloss_by_machine(collection, lambda texts: [{"de rotonde": "The roundabout."}[text] for text in texts])
    assert collection.words == [
        Candidate("ochtend", "de ochtend", "early morning", "Mine"),
        Candidate("keus", "de keus", "choice", "Mine"),
        Candidate("daarna", "daarna", "thereafter, afterwards", "Mine"),
        Candidate("gezellig", "gezellig", "cosy", "Mine"),
        Candidate("vallen", "vallen", "to fall", "Mine"),
        Candidate("rotonde", "de rotonde", "roundabout", "Machine_glossed"),
    ]
    assert collection.skipped[Skip.IN_OTHER_DECK] == ["jongen"]
    assert collection.skipped[Skip.DUPLICATE] == ["de ochtend"]


@pytest.mark.parametrize(
    ("senses", "gloss"),
    [
        (["to change, adjust, to adjust", "to fit"], "to change, adjust"),
        (["a bishop", "bishop's wine"], "bishop"),
        (["bow (ranged weapon), arc"], "bow (ranged weapon), arc"),
        (["introduction (act or process of introducing"], "introduction"),
        (["each of several parallel driving lanes on a road"], "each of several parallel driving lanes on a road"),
        (["expression of surprise: gosh"], "gosh"),
        (["mess as in: a disagreeable mixture of a large quantity of objects in disorder"], "mess"),
    ],
)
def test_short_gloss(senses, gloss):
    assert short_gloss(senses) == gloss


def test_parse_line():
    assert parse_line("  de verrassing = surprise ") == ("verrassing", "de verrassing", "surprise")
    assert parse_line("# comment") is None and parse_line("") is None


def test_deck_config_defaults_its_ids_from_its_name(tmp_path):
    (tmp_path / "deck.json").write_text(json.dumps({
        "name": "Mijn woorden", "tag_prefix": "MW", "media_prefix": "mw", "package": "mijn.apkg", "description": [],
        "complements": ["data"], "sources": {"lists": [{"file": "words.txt"}]},
    }))
    deck = Deck.load(tmp_path)
    assert deck.guid_namespace == "Mijn woorden" and deck.model_id == stable_id("Mijn woorden note type")
    assert deck.lists == (ListSource("words.txt"),) and deck.nt2lex is None
