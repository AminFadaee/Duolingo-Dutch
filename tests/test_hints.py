from duolingo_anki.hints import Note, note_hints


def note(dutch: str, english: str, display: str | None = None, **headword) -> Note:
    return Note(dutch, display or dutch, english, [{"word": dutch, **headword}] if headword else [])


def test_inflected_notes_name_their_inflection():
    hints = note_hints([note("las", "read", pos="verb", lemma="lezen", inflection=["indicative", "past", "singular"])])
    assert hints == {"las": "past"}


def test_groups_are_told_apart_by_inflection_register_and_article():
    hints = note_hints([
        note("klein", "small", pos="adj"),
        note("kleine", "small", pos="adj", lemma="klein", inflection=["attributive", "plural"]),
        note("alsjeblieft", "please", pos="adv"),
        note("alstublieft", "please", pos="intj", register="formal"),
        note("het kopje", "the cup", pos="noun"),
        note("de beker", "the cup", pos="noun"),
    ])
    assert hints == {
        "klein": "", "kleine": "inflected",
        "alsjeblieft": "informal", "alstublieft": "formal",
        "het kopje": "het …", "de beker": "de …",
    }


def test_the_and_to_already_tell_word_types_apart():
    assert note_hints([note("licht", "light", pos="adj"), note("het licht", "the light", pos="noun")]) == {"licht": "", "het licht": ""}


def test_a_register_the_meaning_already_names_is_not_repeated():
    assert note_hints([note("u", "you (formal)", pos="pron", register="formal"), note("jij", "you", pos="pron")]) == {"u": "", "jij": ""}


def test_forms_of_the_same_word_are_not_rivals():
    hints = note_hints([
        note("gaat", "goes", pos="verb", lemma="gaan", inflection=["present", "singular", "third-person"]),
        note("gaan", "goes", pos="verb"),
    ])
    assert hints == {"gaat": "present", "gaan": ""}


def test_synonyms_get_as_many_letters_as_they_need():
    hints = note_hints([note("weer", "again", pos="adv"), note("opnieuw", "again", pos="adv")])
    assert hints == {"weer": "w…", "opnieuw": "o…"}
    hints = note_hints([note("afhalen", "to pick up", pos="verb"), note("aanhalen", "to pick up", pos="verb")])
    assert hints == {"afhalen": "af…", "aanhalen": "aa…"}


def test_reflexive_is_only_a_hint_when_it_tells_notes_apart():
    hints = note_hints([note("zich voelen", "to feel", pos="verb", lemma="voelen"), note("voelen", "to feel", pos="verb")])
    assert hints == {"zich voelen": "reflexive", "voelen": ""}
    assert note_hints([note("zich wassen", "to wash oneself", pos="verb", lemma="wassen")]) == {"zich wassen": ""}


def test_words_of_different_length_are_told_apart_by_their_letter_count():
    hints = note_hints([
        note("de knop", "button", "de knop", pos="noun", senses=["a knob, button"]),
        note("de knoop", "button", "de knoop", pos="noun", senses=["button (fastener)"]),
    ])
    assert hints == {"de knop": "4 letters", "de knoop": "5 letters"}


def test_notes_sharing_one_meaning_are_told_apart():
    hints = note_hints([note("vlug", "quick, fast", pos="adj"), note("snel", "fast; quickly", pos="adj")])
    assert hints == {"vlug": "v…", "snel": "s…"}


def test_notes_of_complemented_decks_are_rivals_without_getting_hints():
    hints = note_hints([note("vlug", "quick, fast", pos="adj")], [note("snel", "fast; quickly", pos="adj")])
    assert hints == {"vlug": "v…"}


def test_a_sense_is_a_hint_only_when_the_note_teaches_it():
    hints = note_hints([
        note("straf", "stern, strong", pos="adj", senses=["heavy, hefty", "spicy"]),
        note("sterk", "strong", pos="adj"),
    ])
    assert hints["straf"] == "…f"


def test_clues_show_at_most_half_the_word_and_fall_back_to_its_ending():
    hints = note_hints([note("achteruit", "backwards", pos="adv"), note("achterstevoren", "backwards", pos="adv")])
    assert hints == {"achteruit": "…t", "achterstevoren": "14 letters"}
    hints = note_hints([note("erg", "very", pos="adv"), note("echt", "very", pos="adv")])
    assert hints == {"erg": "…g", "echt": "…t"}


def test_no_clue_is_shown_when_the_closest_rival_cannot_be_told_apart():
    hints = note_hints([
        note("stom", "stupid", pos="adj"),
        note("stem", "stupid", pos="adj"),
        note("dom", "stupid", pos="adj"),
    ])
    assert hints == {"stom": "", "stem": "", "dom": "d…"}


def test_the_closest_rival_is_the_one_sharing_the_first_written_meaning():
    hints = note_hints([
        note("de rust", "the rest, calm, peace", pos="noun"),
        note("de rest", "the rest", pos="noun"),
        note("de vrede", "the peace", pos="noun"),
    ])
    assert hints["de rust"] == ""


def test_a_partial_clue_is_dropped_when_a_rival_in_a_complemented_deck_shows_it():
    hints = note_hints(
        [note("vlug", "quick, fast", pos="adj")],
        [note("vlot", "quick", pos="adj"), note("vluchtig", "fast", pos="adj")],
        {"vlot": "", "vluchtig": "…g"},
    )
    assert hints == {"vlug": ""}


def test_long_words_get_up_to_two_fifths_of_the_word_as_a_last_resort():
    hints = note_hints([note("verliezen", "to lose", pos="verb"), note("verdienen", "to lose", pos="verb")])
    assert hints == {"verliezen": "…zen", "verdienen": "…nen"}


def test_first_and_last_letter_or_first_letter_and_length_combine_when_nothing_else_works():
    hints = note_hints([
        note("treurig", "sad", pos="adj"),
        note("triest", "sad", pos="adj"),
        note("droevig", "sad", pos="adj"),
    ])
    assert hints["treurig"] == "t…g"
    hints = note_hints([note("dank", "thanks", pos="intj"), note("dunks", "thanks", pos="intj"), note("bank", "thanks", pos="intj")])
    assert hints["dank"] == "d…, 4 letters"
    hints = note_hints([note("och", "oh", pos="intj"), note("oh", "oh", pos="intj"), note("ach", "oh", pos="intj")])
    assert hints["och"] == ""


def test_a_meaning_that_is_the_card_s_own_word_makes_no_rivals():
    hints = note_hints([note("het T-shirt", "the T-shirt", pos="noun"), note("het shirt", "the shirt, T-shirt", pos="noun")])
    assert hints == {"het T-shirt": "", "het shirt": "het s…"}


def test_a_diminutive_is_labelled_against_its_base_word():
    hints = note_hints([
        note("de doos", "the box", pos="noun", lemma="doos", noun={"article": "de", "diminutive": "doosje"}, forms=["doos", "doosje"]),
        note("het doosje", "the box", pos="noun", lemma="doosje", forms=["doosje"]),
    ])
    assert hints == {"de doos": "", "het doosje": "diminutive"}


def test_an_infinitive_ending_is_no_clue():
    hints = note_hints([note("toelaten", "to allow", pos="verb"), note("toestaan", "to allow", pos="verb")])
    assert "…en" not in hints.values() and "…n" not in hints.values()


def test_unrelated_pairs_are_not_rivals():
    notes = [note("de strik", "the bow", pos="noun"), note("de buiging", "the bow", pos="noun")]
    assert note_hints(notes) == {"de strik": "de s…", "de buiging": "de b…"}
    assert note_hints(notes, unrelated={frozenset(("de strik", "de buiging"))}) == {"de strik": "", "de buiging": ""}


def test_a_separable_verb_s_bar_is_not_a_letter():
    hints = note_hints([note("door|heen", "through", pos="adv"), note("doorgaans", "through", pos="adv")])
    assert hints["door|heen"] == "8 letters"


def test_a_participle_that_needs_a_clue_gets_the_short_label():
    participle = ["participle", "past"]
    hints = note_hints([
        note("gebeld", "called", pos="verb", lemma="bellen", inflection=participle),
        note("geroepen", "called", pos="verb", lemma="roepen", inflection=participle),
    ])
    assert hints == {"gebeld": "participle, …d", "geroepen": "participle, 8 letters"}


def test_a_short_clue_also_rules_out_a_formal_rival():
    hints = note_hints([note("krijgen", "to obtain", pos="verb"), note("verwerven", "to obtain", pos="verb", register="formal")])
    assert hints == {"krijgen": "k…", "verwerven": "formal"}
