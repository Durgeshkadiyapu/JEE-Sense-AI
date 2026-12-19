from sense_ai.extraction.pipeline import _question_type


def test_bare_list_headers_are_match_list():
    text = "Q36. LIST-I LIST-II A. Pressure varies inversely with volume. I. Adiabatic process"
    assert _question_type(text, 4) == "MATCH_LIST"


def test_match_compounds_variant_is_match_list():
    text = "Q68. Match the Compounds (List - I) with the appropriate Catalyst/Reagents (List - II)"
    assert _question_type(text, 4) == "MATCH_LIST"


def test_plain_list_mention_is_not_match_list():
    text = "Q2. The values in List-I are used to calculate the displacement of a cyclist."
    assert _question_type(text, 4) == "MCQ"
