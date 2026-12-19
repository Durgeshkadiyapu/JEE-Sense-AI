from sense_ai.domain.math.providers.base import FormulaObservation
from sense_ai.domain.math.reconcile import reconcile


def obs(provider, latex, confidence=0.95):
    return FormulaObservation(provider, provider + "-model", "x.png", latex, confidence, "OK", {})


def evidence():
    return [{
        "atoms": [
            {"char": "5", "role": "operand"},
            {"char": "×", "role": "symbol"},
            {"char": "1", "role": "operand"},
            {"char": "0", "role": "operand"},
            {"char": "−", "role": "symbol"},
            {"char": "1", "role": "operand"},
            {"char": "1", "role": "operand"},
        ]
    }]


def test_provider_agreement_with_native_structure_hint_can_be_canonical_candidate():
    ev = evidence()
    ev[0]["normalized_hint"] = r"5.3\\times10^{-11}m"
    r = reconcile([obs("paddle", r"5.3\\times10^{-11}m"), obs("unimernet", r"5.3\\times10^{-11}m")], ev)
    assert r.status == "CANONICAL_CANDIDATE"
    assert r.canonical is not None


def test_provider_agreement_without_native_hint_goes_to_review_when_structured():
    # Two models agreeing is not proof: without a native structure hint, ^ / _ / fractions cannot be checked.
    r = reconcile([obs("paddle", r"5.3\\times10^{-11}m"), obs("unimernet", r"5.3\\times10^{-11}m")], evidence())
    assert r.status == "REVIEW" and r.canonical is None


def test_provider_disagreement_is_review():
    r = reconcile([obs("paddle", r"5.3\\times10^{-11}m"), obs("unimernet", r"8.48\\times10^{-10}m")], evidence())
    assert r.status.startswith("REVIEW")


def test_single_provider_never_becomes_canonical():
    r = reconcile([obs("paddle", r"x^2")], [{"atoms": [{"char": "x", "role": "operand"}, {"char": "2", "role": "operand"}], "normalized_hint": "x^2"}])
    assert r.status == "REVIEW_SINGLE_PROVIDER"
    assert r.canonical is None


def test_superscript_and_subscript_are_not_equated():
    evidence = [{"atoms": [{"char": "x", "role": "operand"}, {"char": "2", "role": "operand"}], "normalized_hint": "x^2"}]
    r = reconcile([obs("paddle", r"x_2"), obs("unimernet", r"x_2")], evidence)
    assert r.status == "REVIEW"
    assert r.canonical is None


def test_two_providers_agreeing_on_wrong_structure_are_rejected():
    evidence = [{"atoms": [{"char": "x", "role": "operand"}, {"char": "+", "role": "symbol"}, {"char": "2", "role": "operand"}], "normalized_hint": "x+2"}]
    r = reconcile([obs("paddle", r"x^2"), obs("unimernet", r"x^2")], evidence)
    assert r.status == "REVIEW"
    assert r.canonical is None


def test_equivalent_fraction_spellings_can_agree_structurally():
    evidence = [{"atoms": [{"char": "7", "role": "operand"}, {"char": "/", "role": "symbol"}, {"char": "3", "role": "operand"}, {"char": "2", "role": "operand"}], "normalized_hint": "7/32"}]
    r = reconcile([obs("paddle", r"7/32"), obs("unimernet", r"\frac{7}{32}")], evidence)
    assert r.status == "CANONICAL_CANDIDATE"


def test_fraction_structure_is_not_confused_with_concatenation():
    evidence = [{"atoms": [{"char": "7", "role": "operand"}, {"char": "/", "role": "symbol"}, {"char": "3", "role": "operand"}, {"char": "2", "role": "operand"}], "normalized_hint": "7/32"}]
    r = reconcile([obs("paddle", r"732"), obs("unimernet", r"732")], evidence)
    assert r.status == "REVIEW"
    assert r.canonical is None


def _xs():
    return [{"atoms": [{"char": "x", "role": "operand"}, {"char": "2", "role": "operand"}]}]


def test_agreeing_wrong_structures_never_pass_without_hint():
    for latex in ["x^{2}", "x_{2}", "x^{22}"]:
        r = reconcile([obs("paddle", latex), obs("unimernet", latex)], _xs())
        assert r.status == "REVIEW" and r.canonical is None, latex


def test_flat_formula_without_hint_can_still_be_candidate():
    r = reconcile([obs("paddle", "x2"), obs("unimernet", "x2")], _xs())
    assert r.status == "CANONICAL_CANDIDATE"


def test_hint_mismatch_still_blocks_agreeing_providers():
    ev = _xs(); ev[0]["normalized_hint"] = "x^{2}"
    r = reconcile([obs("paddle", "x_{2}"), obs("unimernet", "x_{2}")], ev)
    assert r.status == "REVIEW"
