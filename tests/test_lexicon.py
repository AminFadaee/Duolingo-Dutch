import pytest

from duolingo_anki.lexicon import (
    Part,
    all_forms,
    auxiliary,
    choose_entry,
    content_words,
    noun_article,
    split_headwords,
    verb_parts,
    verb_phrase,
)


def words_and_articles(dutch: str) -> list[tuple[str, str | None]]:
    return [(part.word, part.article) for part in split_headwords(dutch)]


@pytest.mark.parametrize(
    ("dutch", "expected"),
    [
        ("de man", [("man", "de")]),
        ("'t huis", [("huis", "het")]),
        ("de/het drop", [("drop", "de/het")]),
        ("de bon / het bonnetje", [("bon", "de"), ("bonnetje", "het")]),
        ("de brandweerman/brandweervrouw", [("brandweerman", "de"), ("brandweervrouw", "de")]),
        ("de acteur(mas)/actrice(fem)", [("acteur", "de"), ("actrice", "de")]),
        ("(een) beetje", [("beetje", None)]),
        ("het spijt me", [("het spijt me", None)]),
        ("hoe gaat het?", [("hoe gaat het", None)]),
        ("dat/die", [("dat", None), ("die", None)]),
        ("lezen ze/jullie", [("lezen ze", None), ("lezen jullie", None)]),
        ("heeft hij/ze", [("heeft hij", None), ("heeft ze", None)]),
        ("een vraag stellen/doen", [("een vraag stellen", None), ("een vraag doen", None)]),
        ("degene/datgene/diegene", [("degene", None), ("datgene", None), ("diegene", None)]),
        ("al + P.P.", []),
        ("hoe...hoe...", []),
    ],
)
def test_split_headwords(dutch, expected):
    assert words_and_articles(dutch) == expected


def test_separable_and_reflexive_lookups():
    (separable,) = split_headwords("aan|bieden")
    assert separable.word == "aanbieden"
    assert {"aanbieden", "aan bieden"} <= set(separable.lookups)
    (reflexive,) = split_headwords("zich wassen")
    assert "wassen" in reflexive.lookups


@pytest.mark.parametrize(
    ("gender", "article"),
    [("m", "de"), ("f", "de"), ("n", "het"), ("m,n", "de/het"), ("p", "de"), ("?", None)],
)
def test_noun_article(gender, article):
    entry = {"head_templates": [{"name": "nl-noun", "args": {"1": gender}}]}
    assert noun_article(entry) == article


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        ({"name": "nl-conj-st", "args": {}}, "hebben"),
        ({"name": "nl-conj-wk", "args": {"aux": "zijn"}}, "zijn"),
        ({"name": "nl-conj-st", "args": {"trans": "unacc"}}, "zijn"),
        ({"name": "nl-conj-st", "args": {"trans": "erg"}}, "hebben"),
        ({"name": "nl-conj-irr", "args": {"1": "zijn"}}, None),
        (None, None),
    ],
)
def test_auxiliary(template, expected):
    assert auxiliary(template) == expected


def test_separable_verb_parts():
    entry = {
        "word": "opstaan",
        "inflection_templates": [{"name": "nl-conj-st", "args": {"sep": "op", "aux": "zijn"}}],
        "forms": [
            {"form": "opstond", "tags": ["first-person", "past", "singular", "subordinate-clause"]},
            {"form": "stond op", "tags": ["first-person", "main-clause", "past", "singular"]},
            {"form": "stonde op", "tags": ["archaic", "first-person", "main-clause", "past", "singular", "subjunctive"]},
            {"form": "stonden op", "tags": ["main-clause", "past", "plural"]},
            {"form": "opgestaan", "tags": ["participle", "past"]},
        ],
    }
    verb = verb_parts(entry)
    assert (verb.past_singular, verb.past_plural, verb.past_participle) == ("stond op", "stonden op", "opgestaan")
    assert (verb.particle, verb.auxiliary) == ("op", "zijn")


def test_choose_entry_follows_inflections_and_meaning():
    entries = {
        "leest": [
            {"word": "leest", "pos": "noun", "senses": [{"glosses": ["last (shoemaker's form)"]}]},
            {"word": "leest", "pos": "verb", "senses": [{"form_of": [{"word": "lezen"}], "glosses": ["inflection of lezen"]}]},
        ],
        "lezen": [{"word": "lezen", "pos": "verb", "senses": [{"glosses": ["to read"]}]}],
    }
    part = Part("leest", None, ("leest",))
    entry, lemma = choose_entry(part, content_words("read(s) (2nd and 3rd person singular)"), entries)
    assert (entry["pos"], lemma["word"]) == ("verb", "lezen")


def test_choose_entry_prefers_matching_article():
    entries = {
        "punt": [
            {"word": "punt", "pos": "noun", "head_templates": [{"name": "nl-noun", "args": {"1": "n"}}], "senses": []},
            {"word": "punt", "pos": "noun", "head_templates": [{"name": "nl-noun", "args": {"1": "m"}}], "senses": []},
        ],
    }
    entry, _ = choose_entry(Part("punt", "de", ("punt",)), set(), entries)
    assert noun_article(entry) == "de"


def test_verb_phrase_uses_forms_of_its_last_word():
    entries = {
        "komen": [{
            "word": "komen", "pos": "verb", "senses": [{"glosses": ["to come"]}],
            "inflection_templates": [{"name": "nl-conj-st", "args": {"aux": "zijn"}}],
            "forms": [{"form": "kwamen", "tags": ["past", "plural"]}, {"form": "gekomen", "tags": ["participle", "past"]}],
        }],
    }
    phrase = verb_phrase(Part("in opstand komen", None, ("in opstand komen",)), entries)
    assert phrase.verb.particle == "in opstand"
    assert {"kwamen in opstand", "in opstand gekomen"} <= set(phrase.forms)


def test_choose_entry_prefers_a_verb_for_a_to_gloss():
    entries = {
        "aanvragen": [
            {"word": "aanvragen", "pos": "verb", "senses": [{"glosses": ["to request, to apply for, to order"]}]},
            {"word": "aanvragen", "pos": "noun", "senses": [{"form_of": [{"word": "aanvraag"}], "glosses": ["plural of aanvraag"]}]},
        ],
        "aanvraag": [{"word": "aanvraag", "pos": "noun", "senses": [{"glosses": ["application, request (act of applying)"]}]}],
    }
    part = Part("aanvragen", None, ("aanvragen",))
    entry, _ = choose_entry(part, content_words("to apply"), entries, verb_glossed=True)
    assert entry["pos"] == "verb"


def test_forms_without_letters_are_dropped():
    hartig = {"word": "hartig", "forms": [
        {"form": "hartiger", "tags": ["comparative"]},
        {"form": "-", "tags": ["predicative", "partitive"]},
        {"form": "hartigst", "tags": ["superlative"]},
    ]}
    assert all_forms("hartig", hartig) == ["hartig", "hartiger", "hartigst"]


def personal_pronouns(word: str) -> dict:
    rows = [
        ("ik", "first-person singular stressed subjective"), ("'k", "first-person singular unstressed subjective"),
        ("mij", "first-person singular stressed objective"), ("me", "first-person singular unstressed objective"),
        ("jij", "second-person singular stressed subjective"), ("je", "second-person singular unstressed subjective"),
        ("u", "formal second-person singular stressed subjective"),
        ("-", "formal second-person singular unstressed subjective"),
        ("zich", "formal second-person possessive predicative reflexive"),
        ("u", "formal second-person possessive predicative reflexive"),
        ("het", "neuter third-person singular stressed subjective"),
        ("wij", "first-person plural stressed subjective"), ("we", "first-person plural unstressed subjective"),
        ("ons", "first-person plural stressed objective"),
        ("jullie", "second-person plural stressed subjective"), ("je", "second-person plural unstressed subjective"),
    ]
    forms = [{"form": form, "tags": ["personal", "pronoun", *tags.split()]} for form, tags in rows]
    return {"word": word, "pos": "pron", "forms": [{"form": "l-self", "tags": ["inflection-template"]}, *forms]}


def test_a_pronoun_without_stress_rows_keeps_its_own_rows():
    zich = {"word": "zich", "pos": "pron", "forms": [
        {"form": "me", "tags": ["first-person", "personal", "pronoun", "reflexive"]},
        {"form": "zich", "tags": ["personal", "pronoun", "reflexive", "third-person"]},
        {"form": "hem", "tags": ["third-person", "masculine", "personal", "pronoun", "objective", "stressed"]},
    ]}
    assert all_forms("zich", zich) == ["zich"]


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("wij", ["we", "wij"]),
        ("mij", ["me", "mij"]),
        ("u", ["u"]),
        ("jullie", ["je", "jullie"]),
        ("je", ["je", "jij", "jullie"]),
    ],
)
def test_pronouns_keep_only_their_own_row_of_the_shared_table(word, expected):
    assert all_forms(word, personal_pronouns(word)) == expected


def test_choose_entry_ignores_notes_and_breaks_ties_on_the_first_gloss():
    entries = {
        "monster": [
            {"word": "monster", "pos": "noun", "senses": [{"glosses": ["a monster, terrifying creature"]}]},
            {"word": "monster", "pos": "noun", "senses": [{"glosses": ["sample; small representative quantity"]}]},
        ],
        "je": [
            {"word": "je", "pos": "pron", "senses": [{"glosses": ["one, people, you"]}]},
            {"word": "je", "pos": "det", "senses": [{"glosses": ["your"]}]},
        ],
    }
    entry, _ = choose_entry(Part("monster", "het", ("monster",)), content_words("sample"), entries)
    assert entry["senses"][0]["glosses"] == ["sample; small representative quantity"]
    entry, _ = choose_entry(Part("je", None, ("je",)), content_words("you your"), entries, first_gloss=content_words("you"))
    assert entry["pos"] == "pron"


def test_choose_entry_keeps_a_word_over_a_verb_it_inflects_unless_taught_as_a_verb():
    entries = {
        "dun": [
            {"word": "dun", "pos": "adj", "senses": [{"glosses": ["thin"]}]},
            {"word": "dun", "pos": "verb", "senses": [{"form_of": [{"word": "dunnen"}], "glosses": ["inflection of dunnen"]}]},
        ],
        "dunnen": [{"word": "dunnen", "pos": "verb", "senses": [{"glosses": ["to thin"]}]}],
    }
    part = Part("dun", None, ("dun",))
    entry, _ = choose_entry(part, content_words("thin"), entries)
    assert entry["pos"] == "adj"
    entry, lemma = choose_entry(part, content_words("thin"), entries, verb_skill=True)
    assert (entry["pos"], lemma["word"]) == ("verb", "dunnen")


def test_an_infinitive_glossed_as_a_verb_is_not_read_as_its_participle():
    lemma = {"word": "vergeven", "pos": "verb", "senses": [{"glosses": ["to forgive"]}]}
    participle = {"word": "vergeven", "pos": "verb", "senses": [{"form_of": [{"word": "vergeven"}], "glosses": ["past participle of vergeven"]}]}
    entries = {"vergeven": [participle, lemma]}
    entry, _ = choose_entry(Part("vergeven", None, ("vergeven",)), content_words("to forgive"), entries, verb_glossed=True)
    assert entry is lemma
