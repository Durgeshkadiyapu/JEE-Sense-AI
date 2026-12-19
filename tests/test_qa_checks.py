from sense_ai.qa.checks import (
    FAIL, PASS, WARN, check_key_type, check_math_displacement, check_options, check_stem, evaluate_paper,
)


def opts(n=4, text="x"):
    return [{"label": str(i + 1), "text": text} for i in range(n)]


def mcq(n=1, text="Q1. A body of mass m moves with speed v on a smooth floor.", options=None):
    return {"question_number": n, "type": "MCQ", "text": text, "options": options if options is not None else opts()}


def num(n=1, text="Q1. Find the value of the resistance in the circuit shown here."):
    return {"question_number": n, "type": "NUMERICAL", "text": text, "options": []}


# --- key / type consistency
def test_mcq_with_option_key_passes():
    assert check_key_type(mcq(), "3").status == PASS


def test_mcq_with_numeric_key_fails():
    r = check_key_type(mcq(), "17")
    assert r.status == FAIL and "17" in r.detail


def test_numerical_with_numeric_key_passes():
    assert check_key_type(num(), "100").status == PASS and check_key_type(num(), "2.5").status == PASS


def test_numerical_with_non_numeric_key_fails():
    assert check_key_type(num(), "A").status == FAIL


def test_missing_key_fails():
    assert check_key_type(mcq(), None).status == FAIL


# --- stem sanity (the Q23 defect: header captured as the question)
def test_header_only_stem_fails():
    q = mcq(text="Q23. JEE Main 2023 (25 Jan Shift 1)")
    assert check_stem(q).status == FAIL


def test_promo_line_inside_text_fails():
    q = mcq(text="Q5. A long enough question about forces and motion Join the Most Relevant Test Series for JEE Main")
    assert check_stem(q).status == FAIL


def test_normal_stem_passes():
    assert check_stem(mcq()).status == PASS


# --- options
def test_missing_option_fails():
    assert check_options(mcq(options=opts(3))).status == FAIL


def test_visual_only_option_warns():
    o = opts()
    o[1] = {"label": "2", "text": "", "visual_only": True}
    assert check_options(mcq(options=o)).status == WARN


def test_numerical_with_options_fails():
    q = num()
    q["options"] = opts()
    assert check_options(q).status == FAIL


# --- displaced math (the real Q23 text)
def test_displaced_symbol_is_flagged():
    t = ("Q23.All electromagnetic wave is transporting energy in the negative  direction. At a certain point\n"
         "z\nthe direction of electric field of the wave is along positive  direction.\ny\nmagnetic field?")
    assert check_math_displacement(mcq(text=t)).status == WARN


def test_clean_text_not_flagged():
    assert check_math_displacement(mcq()).status == PASS


# --- paper-level verdict
def test_paper_aligned():
    qs = [mcq(1), num(2)]
    v = evaluate_paper(qs, [{"question_number": 1, "answer": "2"}, {"question_number": 2, "answer": "40"}])
    assert v.key_alignment == "ALIGNED_TYPE_CHECK_PASSED" and not v.mismatched_questions


def test_paper_suspect_when_key_incompatible():
    qs = [mcq(1), mcq(2)]
    v = evaluate_paper(qs, [{"question_number": 1, "answer": "2"}, {"question_number": 2, "answer": "45"}])
    assert v.key_alignment == "SUSPECT" and v.mismatched_questions == [2]


def test_paper_suspect_when_numbering_broken_or_key_short():
    qs = [mcq(1), mcq(3)]
    v = evaluate_paper(qs, [{"question_number": 1, "answer": "2"}])
    assert v.key_alignment == "SUSPECT" and not v.numbering_ok


# --- regression tests from real data (31 Jan 2023 Q43/Q48, 30 Jan 2024 Q82)
def test_phrase_question_paper_in_stem_is_not_furniture():
    q = mcq(text="Q82.In an examination of Mathematics paper, there are 20 questions and the question paper is divided into three sections")
    assert check_stem(q).status == PASS


def test_standalone_header_lines_are_furniture():
    q = mcq(text="Q9. A long enough stem about motion of a particle\nQuestion Paper\nJEE Main Previous Year Paper")
    assert check_stem(q).status == FAIL


def test_short_real_stem_warns_not_fails():
    assert check_stem(mcq(text="Q43.Nd2 + = ______")).status == WARN


def test_empty_stem_fails_as_image_only():
    r = check_stem(mcq(text="Q48."))
    assert r.status == FAIL and "image-only" in r.detail
