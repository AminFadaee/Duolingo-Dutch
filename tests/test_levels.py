import pytest

from duolingo_anki.levels import STUDY_PATH, Basis, Evidence, Graded, Grader, NT2Lex, Tier, assign_tiers, grade_all, percentiles, study_order

NT2LEX = NT2Lex(
    evidence={
        "ik": {"VNW": Evidence("A1", True)},
        "eten": {"WW": Evidence("A1", True)},
        "huren": {"WW": Evidence("A2", True)},
        "auto": {"N": Evidence("A1", True)},
        "opstand": {"N": Evidence("B1", True)},
        "in": {"VZ": Evidence("A1", True)},
        "komen": {"WW": Evidence("A1", True)},
        "regen": {"N": Evidence("A2", True)},
        "bui": {"N": Evidence("B1", True)},
        "dun": {"ADJ": Evidence("A2", True), "WW": Evidence("B2", False)},
        "schattig": {"ADJ": Evidence("B1", False)},
        "warenhuis": {"N": Evidence("C1", False)},
        "waren": {"N": Evidence("A1", True)},
        "huis": {"N": Evidence("A1", True)},
        "levend": {"ADJ": Evidence("C1", False)},
        "leven": {"WW": Evidence("A1", True)},
        "twee": {"TW": Evidence("A1", True), "TW(rang)": Evidence("A2", True)},
        "uitvoeren": {"WW": Evidence("B1", True)},
        "kleed": {"N": Evidence("A1", True)},
        "metalen": {"ADJ": Evidence("C1", True)},
        "metaal": {"N": Evidence("A2", False)},
        "rechter": {"N": Evidence("A2", True)},
        "lijk": {"N": Evidence("A2", True)},
    },
    usage={word: [1.0] * 5 for word in (
        "ik", "eten", "huren", "auto", "opstand", "in", "komen", "regen", "bui", "dun", "schattig", "warenhuis", "waren", "huis",
        "levend", "leven", "twee", "uitvoeren", "kleed", "metalen", "metaal", "rechter", "lijk",
    )},
)
WIKTIONARY = {
    "eet": [{"word": "eet", "senses": [{"form_of": [{"word": "eten"}]}]}],
    "huurauto": [{"word": "huurauto", "etymology_templates": [{"name": "compound", "args": {"1": "nl", "2": "huren", "3": "auto"}}]}],
    "levend": [{"word": "levend", "senses": [{"form_of": [{"word": "leven"}]}]}],
    "uitvoerende": [{"word": "uitvoerende", "senses": [{"form_of": [{"word": "uitvoerend"}]}]}],
    "uitvoerend": [{"word": "uitvoerend", "senses": [{"form_of": [{"word": "uitvoeren"}]}]}],
    "metaal": [{"word": "metaal", "pos": "noun", "forms": [{"form": "metalen", "tags": ["plural"]}]}],
    "warenhuis": [{"word": "warenhuis", "etymology_templates": [{"name": "compound", "args": {"1": "nl", "2": "waren", "3": "huis"}}]}],
}


def grade(dutch: str, headwords: list[dict]) -> Graded | None:
    return Grader(NT2LEX, WIKTIONARY).grade(dutch, headwords)


def test_a_word_takes_its_first_level_in_several_textbooks_for_its_word_type():
    assert grade("dun", [{"word": "dun", "lemma": "dun", "pos": "adj"}]) == Graded("A2", Basis.TEXTBOOKS, usage=2.0)


def test_a_word_in_a_single_textbook_is_marked_as_such():
    assert grade("schattig", [{"word": "schattig", "lemma": "schattig", "pos": "adj"}]).basis == Basis.TEXTBOOK


@pytest.mark.parametrize(
    ("dutch", "headwords", "level", "parts"),
    [
        ("de huurauto", [{"word": "huurauto", "lemma": "huurauto", "pos": "noun"}], "A2", ("huren", "auto")),
        ("de regenbui", [{"word": "regenbui", "lemma": "regenbui", "pos": "noun"}], "B1", ("regen", "bui")),
        ("ik eet", [{"word": "ik eet"}], "A1", ("ik", "eet")),
        ("in opstand komen", [{"word": "in opstand komen", "lemma": "komen", "pos": "verb"}], "B1", ("in", "opstand", "komen")),
    ],
)
def test_compounds_and_phrases_take_their_hardest_part(dutch, headwords, level, parts):
    assert grade(dutch, headwords) == Graded(level, Basis.PARTS, parts)


@pytest.mark.parametrize(("dutch", "level", "basis"), [("warenhuis", "A1", Basis.PARTS), ("levend", "A1", Basis.TEXTBOOKS)])
def test_a_single_textbook_level_gives_way_to_a_compound_or_base_word_seen_more_widely(dutch, level, basis):
    graded = grade(dutch, [{"word": dutch, "lemma": dutch}])
    assert (graded.level, graded.basis) == (level, basis)


def test_ordinals_take_the_ordinal_row_of_their_number():
    assert grade("tweede", [{"word": "tweede", "lemma": "tweede", "pos": "adj"}]).level == "A2"
    assert grade("twee", [{"word": "twee", "lemma": "twee", "pos": "num"}]).level == "A1"


def test_base_words_are_followed_two_steps():
    assert grade("uitvoerende", [{"word": "uitvoerende", "lemma": "uitvoerende"}]).level == "B1"


def test_plurals_link_nouns_only():
    plural_of = {"kleren": ["kleed"]}
    assert Grader(NT2LEX, WIKTIONARY, plural_of).grade("de kleren", [{"word": "kleren", "lemma": "kleren", "pos": "noun"}]).level == "A1"
    assert grade("het metaal", [{"word": "metaal", "lemma": "metaal", "pos": "noun"}]).level == "A2"


def test_a_split_never_ends_in_a_suffix():
    assert Grader(NT2LEX, WIKTIONARY).split("rechterlijk") == []


def test_names_are_a1():
    assert grade("Afrika", [{"word": "Afrika", "lemma": "Afrika", "pos": "name"}]) == Graded("A1", Basis.NAME)
    assert grade("het Gravensteen", []) == Graded("A1", Basis.NAME)


def test_judged_levels_fill_gaps_and_fail_when_stale():
    lexicon = [{"dutch": "hoi", "headwords": [{"word": "hoi", "lemma": "hoi", "pos": "intj"}]}]
    graded, ungraded = grade_all(lexicon, Grader(NT2LEX, WIKTIONARY), {"hoi": "A1"})
    assert graded["hoi"] == Graded("A1", Basis.JUDGED) and not ungraded
    with pytest.raises(ValueError, match="ik"):
        grade_all([{"dutch": "ik", "headwords": [{"word": "ik", "lemma": "ik", "pos": "pron"}]}], Grader(NT2LEX, WIKTIONARY), {"ik": "A1"})


def test_tiers_rank_words_within_their_level():
    graded = {f"w{index}": Graded("A1", Basis.TEXTBOOKS, usage=float(index)) for index in range(10)}
    graded["rare"] = Graded("A1", Basis.TEXTBOOK, usage=100.0)
    graded["Afrika"] = Graded("A1", Basis.NAME)
    frequency = {dutch: float(index) for index, dutch in enumerate(graded)}
    tiers = assign_tiers(graded, dict.fromkeys(graded, "noun"), [frequency])
    assert tiers["w9"] == Tier.ESSENTIAL and tiers["w0"] == Tier.EXTENDED
    assert tiers["rare"] == Tier.CORE
    assert tiers["Afrika"] == Tier.EXTENDED


def test_tiers_average_their_signals_and_shares_can_differ_by_level():
    graded = {f"w{index}": Graded("A1", Basis.TEXTBOOKS, usage=float(index)) for index in range(10)}
    early = {f"w{index}": float(-index) for index in range(10)}
    tiers = assign_tiers(graded, dict.fromkeys(graded, "noun"), [early], {"A1": (0.5, 0.9)})
    assert sum(tier == Tier.ESSENTIAL for tier in tiers.values()) == 5
    assert sum(tier == Tier.EXTENDED for tier in tiers.values()) == 1


def test_tiers_rank_each_word_type_on_its_own():
    graded = {"de": Graded("A1", Basis.TEXTBOOKS, usage=9.0), "fiets": Graded("A1", Basis.TEXTBOOKS, usage=1.0)}
    groups = {"de": "other", "fiets": "noun"}
    assert assign_tiers(graded, groups, [])["fiets"] == Tier.ESSENTIAL


def test_percentiles_spread_from_zero_to_one():
    assert percentiles({"a": 1.0, "b": 5.0, "c": 3.0}) == {"a": 0.0, "c": 0.5, "b": 1.0}


def test_the_study_path_mixes_levels_and_tiers():
    levels = {"a": {"level": "A1", "tier": "Extended"}, "b": {"level": "B1", "tier": "Essential"}, "c": {"level": "A2", "tier": "Core"}}
    assert sorted(levels, key=lambda dutch: study_order(dutch, levels)) == ["c", "b", "a"]
    assert study_order("unknown", levels) == (len(STUDY_PATH), 0.0)
