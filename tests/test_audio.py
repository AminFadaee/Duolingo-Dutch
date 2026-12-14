import pytest

from duolingo_anki.audio import VOICES, file_name, voice_for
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
