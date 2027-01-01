import hashlib

import pytest

from duolingo_anki.audio import VOICES, Speaker, file_name, pronounced, voice_for
from duolingo_anki.cards import spoken_text


@pytest.mark.parametrize(
    ("dutch", "spoken"),
    [
        ("de man", "de man"),
        ("de bon / het bonnetje", "de bon, het bonnetje"),
        ("aan|bieden", "aanbieden"),
        ("de acteur(mas)/actrice(fem)", "de acteur, actrice"),
        ("Zuid-Afrika", "Zuid-Afrika"),
        ("noch...noch", None),
        ("al + P.P.", None),
        ("schoon-", None),
        ("-talig", None),
        ("half-(zus/broer)", None),
    ],
)
def test_spoken_text(dutch, spoken):
    assert spoken_text(dutch) == spoken


def test_voice_depends_only_on_the_text():
    assert voice_for("de man") == voice_for("de man") in VOICES
    assert {voice_for(f"woord {n}") for n in range(20)} == set(VOICES)


def test_file_name_depends_on_voice_text_and_speed():
    assert file_name("de man", "F1") == file_name("de man", "F1")
    assert file_name("de man", "F1") != file_name("de man", "M1")
    assert file_name("de man", "F1", 0.9) != file_name("de man", "F1")


def test_file_name_is_unchanged_for_unaccented_text():
    assert file_name("de man", "F1", 0.9) == f"nl-{hashlib.sha256(b'F1:0.9:de man').hexdigest()[:16]}.mp3"


@pytest.mark.parametrize(
    ("text", "spoken"),
    [
        ("het been", "het beeen"),
        ("Been en benen.", "Beeen en benen."),
        ("Ik ben gebeend.", "Ik ben gebeend."),
    ],
)
def test_words_the_engine_says_in_english_are_respelled(text, spoken):
    assert pronounced(text) == spoken
    assert file_name(text, "F1", 0.9) == file_name(spoken, "F1", 0.9)


def test_speakable_keeps_accents_as_combining_marks():
    speaker = Speaker()
    speaker.__dict__["supported"] = set("abdeilnoptv \u0308")
    assert speaker.speakable("de patiënt") == "de patie\u0308nt"
    assert speaker.speakable("beïnvloeden") == "bei\u0308nvloeden"
    assert speaker.speakable("ø") == ""


@pytest.mark.parametrize(
    ("dutch", "typed"),
    [
        ("de bon / het bonnetje", "de bon"),
        ("heeft hij/ze", "heeft hij"),
        ("aan|bieden", "aanbieden"),
        ("noch...noch", None),
    ],
)
def test_typed_text_is_the_first_alternative(dutch, typed):
    from duolingo_anki.cards import typed_text
    assert typed_text(dutch) == typed
