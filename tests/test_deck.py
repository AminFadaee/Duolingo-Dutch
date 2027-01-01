import json
import sqlite3
import zipfile

import genanki
import pytest

from duolingo_anki.deck import FIELDS, build_deck
from duolingo_anki.guids import GuidError

WORDS = [
    {"dutch": "de man", "translation": "the man", "tag": "Basics_1"},
    {"dutch": "kleine", "translation": "small", "tag": "Adjectives"},
    {"dutch": "klein", "translation": "small", "tag": "Adjectives"},
    {"dutch": "Gent", "translation": "Ghent", "tag": "Belgium"},
    {"dutch": "de winterkleren", "translation": "winter clothes", "tag": "Clothing"},
]
LEXICON = {
    "de man": [{"word": "man", "pos": "noun", "lemma": "man", "noun": {"article": "de", "plural": "mannen"}, "forms": ["man", "mannen"], "senses": ["man", "husband"]}],
    "kleine": [{"word": "kleine", "pos": "adj", "lemma": "klein", "forms": ["klein", "kleine"], "inflection": ["attributive", "plural"]}],
    "klein": [{"word": "klein", "pos": "adj", "lemma": "klein", "forms": ["klein", "kleine"]}],
    "Gent": [{"word": "Gent", "pos": "name", "lemma": "Gent"}],
    "de winterkleren": [{"word": "winterkleren"}],
}
EXAMPLES = {
    "de man": {"text": "Kleren maken de man.", "translation": "Clothes make the man.", "match": "man", "source": "tatoeba", "url": "https://tatoeba.org/en/sentences/show/375962"},
    "kleine": {"text": "Ik heb een kleine auto.", "translation": "I have a small car.", "match": "kleine", "source": "tatoeba"},
    "klein": {"text": "Het huis is klein.", "translation": "The house is small.", "match": "klein", "source": "tatoeba"},
    "Gent": {"text": "Gent is mooi.", "translation": "Ghent is beautiful.", "match": "gent", "source": "tatoeba"},
}


def write_data(directory):
    (directory / "audio").mkdir(parents=True)
    audio = []
    for number, dutch in enumerate(LEXICON):
        clips = {"word": {"text": dutch, "file": f"w{number}.mp3"}}
        if dutch in EXAMPLES:
            clips["sentence"] = {"text": EXAMPLES[dutch]["text"], "file": f"s{number}.mp3"}
        for clip in clips.values():
            (directory / "audio" / clip["file"]).write_bytes(b"mp3")
        audio.append({"dutch": dutch, "voice": "F1", **clips})
    files = {
        "words.json": WORDS,
        "lexicon.json": {"entries": [{"dutch": dutch, "headwords": headwords} for dutch, headwords in LEXICON.items()]},
        "sentences.json": {"entries": [{"dutch": dutch, **({"example": EXAMPLES[dutch]} if dutch in EXAMPLES else {})} for dutch in LEXICON]},
        "audio.json": {"entries": audio},
        "levels.json": {"entries": [{"dutch": "de man", "level": "A1", "tier": "Essential"}]},
        "word_overrides.json": {"glosses": {}, "articles": {}, "removed": []},
        "guid_aliases.json": {},
        "deck.json": {
            "name": "Duolingo Dutch", "tag_prefix": "DD", "media_prefix": "dd", "package": "duolingo_dutch.apkg",
            "model_id": 1759241381, "guid_namespace": None, "description": ["The vocabulary of Duolingo's Dutch course."],
        },
    }
    for name, content in files.items():
        (directory / name).write_text(json.dumps(content), encoding="utf-8")


def notes(package):
    with zipfile.ZipFile(package) as archive:
        archive.extract("collection.anki2", package.parent)
    database = sqlite3.connect(package.parent / "collection.anki2")
    rows = database.execute("select guid, flds from notes").fetchall()
    return {fields.split("\x1f")[0]: (guid, dict(zip(FIELDS, fields.split("\x1f")))) for guid, fields in rows}


@pytest.fixture
def built(tmp_path):
    write_data(tmp_path / "data")
    build_deck(tmp_path / "data", tmp_path / "build", tmp_path / "deck.apkg")
    return notes(tmp_path / "deck.apkg")


def test_guids_follow_the_dutch_key(built):
    assert {dutch: guid for dutch, (guid, _) in built.items()} == {dutch: genanki.guid_for(dutch) for dutch in LEXICON}


def test_field_values(built):
    man = built["de man"][1]
    assert (man["Dutch"], man["English"], man["TypeAnswer"]) == ("de man", "the man", "de man")
    assert man["Sentence"] == "Kleren maken de <b>man</b>."
    assert man["OtherMeanings"] == "husband"
    assert man["Listen"] == "1"
    assert man["SentenceAudio"] == '<audio src="_dd-s0.mp3" preload="none"></audio>'
    assert built["kleine"][1]["Hint"] == "inflected"
    assert built["klein"][1]["Hint"] == ""
    assert built["Gent"][1]["Listen"] == ""
    assert man["Level"] == "A1 · Essential"
    assert built["klein"][1]["Level"] == ""


def test_notes_are_tagged_with_their_level(tmp_path):
    write_data(tmp_path / "data")
    build_deck(tmp_path / "data", tmp_path / "build", tmp_path / "deck.apkg")
    with zipfile.ZipFile(tmp_path / "deck.apkg") as archive:
        archive.extract("collection.anki2", tmp_path)
    tags = dict(sqlite3.connect(tmp_path / "collection.anki2").execute("select substr(flds, 1, instr(flds, char(31)) - 1), tags from notes"))
    assert "DD::Level::A1::Essential" in tags["de man"].split()
    assert "DD::Level" not in tags["klein"]


def test_words_without_a_sentence_are_kept(built):
    clothes = built["de winterkleren"][1]
    assert (clothes["Sentence"], clothes["SentenceAudio"], clothes["Source"]) == ("", "", "")
    assert clothes["WordAudio"].startswith("[sound:")


def test_a_renamed_word_needs_an_alias(tmp_path):
    data = tmp_path / "data"
    write_data(data)
    build_deck(data, tmp_path / "build", tmp_path / "deck.apkg")
    words = [{**word, "dutch": "man"} if word["dutch"] == "de man" else word for word in WORDS]
    (data / "words.json").write_text(json.dumps(words), encoding="utf-8")
    for name, key in (("lexicon.json", "entries"), ("sentences.json", "entries"), ("audio.json", "entries")):
        content = json.loads((data / name).read_text(encoding="utf-8"))
        content[key] = [{**item, "dutch": "man"} if item["dutch"] == "de man" else item for item in content[key]]
        (data / name).write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(GuidError, match='"de man": "man"'):
        build_deck(data, tmp_path / "build", tmp_path / "deck.apkg")
    (data / "guid_aliases.json").write_text(json.dumps({"de man": "man"}), encoding="utf-8")
    build_deck(data, tmp_path / "build", tmp_path / "deck.apkg")
    assert notes(tmp_path / "deck.apkg")["man"][0] == genanki.guid_for("de man")


def test_source_line_names_written_sentences_and_translations():
    from duolingo_anki.deck import source_html
    assert source_html({"source": "deck", "written": "sentence"}) == "Written for this deck"
    assert source_html({"source": "tatoeba", "url": "https://t/1", "written": "translation"}) == '<a href="https://t/1">Tatoeba</a> · translation written for this deck'


def test_a_deck_can_follow_the_study_path(tmp_path):
    data = tmp_path / "data"
    write_data(data)
    config = json.loads((data / "deck.json").read_text(encoding="utf-8"))
    (data / "deck.json").write_text(json.dumps({**config, "order": "levels"}), encoding="utf-8")
    (data / "levels.json").write_text(json.dumps({"entries": [
        {"dutch": "de man", "level": "A1", "tier": "Extended", "frequency": 6.0},
        {"dutch": "klein", "level": "A2", "tier": "Essential", "frequency": 5.0},
        {"dutch": "Gent", "level": "A1", "tier": "Essential", "frequency": 3.0},
        {"dutch": "kleine", "level": "A1", "tier": "Essential", "frequency": 4.0},
    ]}), encoding="utf-8")
    build_deck(data, tmp_path / "build", tmp_path / "deck.apkg")
    with zipfile.ZipFile(tmp_path / "deck.apkg") as archive:
        archive.extract("collection.anki2", tmp_path)
    rows = sqlite3.connect(tmp_path / "collection.anki2").execute(
        "select substr(n.flds, 1, instr(n.flds, char(31)) - 1) from cards c join notes n on n.id = c.nid where c.ord = 0 order by c.due"
    ).fetchall()
    assert [dutch for (dutch,) in rows] == ["kleine", "Gent", "klein", "de man", "de winterkleren"]


def test_other_meanings_can_be_corrected_and_fail_when_stale(tmp_path):
    data = tmp_path / "data"
    write_data(data)
    overrides = {"glosses": {}, "articles": {}, "removed": [], "other_meanings": {"de man": {"husband": "husband, spouse"}}}
    (data / "word_overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
    build_deck(data, tmp_path / "build", tmp_path / "deck.apkg")
    assert notes(tmp_path / "deck.apkg")["de man"][1]["OtherMeanings"] == "husband, spouse"
    overrides["other_meanings"] = {"de man": {"boss": ""}}
    (data / "word_overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
    with pytest.raises(ValueError, match="de man: boss"):
        build_deck(data, tmp_path / "build", tmp_path / "deck2.apkg")


def test_hints_can_be_corrected_and_fail_when_stale(tmp_path):
    data = tmp_path / "data"
    write_data(data)
    overrides = {"hints": {"kleine": {"inflected": "inflected, kl…"}}}
    (data / "word_overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
    build_deck(data, tmp_path / "build", tmp_path / "deck.apkg")
    assert notes(tmp_path / "deck.apkg")["kleine"][1]["Hint"] == "inflected, kl…"
    overrides["hints"] = {"kleine": {"past": ""}}
    (data / "word_overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
    with pytest.raises(ValueError, match="kleine: 'past'"):
        build_deck(data, tmp_path / "build", tmp_path / "deck2.apkg")
