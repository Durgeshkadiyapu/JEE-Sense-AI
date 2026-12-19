from pathlib import Path

from sense_ai.domain.math.providers.base import FormulaObservation


def test_formula_observation_is_append_only():
    obs = FormulaObservation("test", "unit", "crop.png", "x^2", 0.9, "OK")
    d = obs.to_dict()
    assert d["latex"] == "x^2"
    assert d["source_image"] == "crop.png"
    assert d["provider"] == "test"
