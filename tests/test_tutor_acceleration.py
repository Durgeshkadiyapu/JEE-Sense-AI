"""Verify local GPU lifecycle and early-exit equivalence without loading any model."""

import json
from types import SimpleNamespace

import httpx
import pytest
from test_hybrid_tutor import job, pilot, sample, wait  # noqa: F401

from app.api.v1.endpoints import hybrid, vision, vision_runner
from app.api.v1.endpoints import tutor_acceleration as fast


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    fast.close()
    monkeypatch.setenv("JEE_TUTOR_ENGINE", "local-vulkan")
    monkeypatch.setattr(fast, "IDLE_SECONDS", 60)
    yield
    fast.close()


class FakeRunner:
    def __init__(self):
        self.proc = SimpleNamespace(poll=lambda: None)
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True


def test_idle_expiration_and_failed_runner(monkeypatch):
    monkeypatch.setattr(vision_runner, "Runner", FakeRunner)
    with fast.session() as first:
        first_epoch = fast._epoch
    with fast.session() as second:
        assert second is first and not second.closed
    fast.close(first_epoch)
    assert not first.closed
    fast.close(fast._epoch)
    assert first.closed
    with pytest.raises(vision.Unavailable), fast.session() as third:
        raise httpx.ConnectError("offline")
    assert third.closed
    with fast.session() as fourth:
        assert fourth is not third


@pytest.mark.parametrize(
    "first,second",
    [
        ("58", "58.00"),
        ("58", "57"),
        ("57", "57"),
        ("unreadable", "58"),
        ("58 joules", "58"),
        ("58", "58 joules"),
    ],
)
def test_short_circuit_matches_two_pass_policy(first, second):
    row = {"type": "NUMERICAL", "printed_answer": "58"}
    one, two = sample(first), sample(second)
    one.readable = first != "unreadable"
    prior = hybrid.assess(row, [one, two])
    skip = fast.first_blocker(row, one, hybrid.equivalent)
    assert (prior is None) == ((skip or hybrid.assess(row, [one, two])) is None)
    if skip:
        assert prior is not None


@pytest.mark.usefixtures("pilot")
@pytest.mark.parametrize("initial,expected,calls", [("57", "held", 1), ("58", "pending_review", 2)])
def test_valid_trials_still_need_review(request, monkeypatch, initial, expected, calls):
    a, _, path, row, _, _ = request.getfixturevalue("pilot")
    observed = []
    monkeypatch.setattr(vision_runner, "Runner", FakeRunner)

    def solve(worker, raw, kind, second):
        observed.append((kind, second))
        return sample("58" if second else initial), "ok", {}

    monkeypatch.setattr(vision_runner, "infer", solve)
    a.post(path + "/submit").raise_for_status()
    url = path + "/tutor/pilot"
    a.post(url + "/generate").raise_for_status()
    assert wait(row) == expected
    assert len(observed) == calls
    assert job()["digest"].startswith("local-vulkan:")
    assert a.get(url + "?stage=solution").json()["explanation"] is None


def test_decode_strict():
    draft = sample()
    s = draft.model_dump_json()
    assert vision_runner.decode(s) == draft
    for invalid in (s[:-1], s + " trailing", s[:-1] + ',"answer":"42"}', s.replace('"58"', "58")):
        with pytest.raises(ValueError):
            vision_runner.decode(invalid)
    math = json.loads(s)
    math["steps"] = [r"Compute $\frac{a}{b}$ here"]
    proper = json.dumps(math)
    for text in [proper, proper.replace(chr(92) * 2, chr(92))]:
        assert vision_runner.decode(text).steps == math["steps"]


def test_invalid_and_truncated_cannot_pass():
    payload = sample().model_dump_json()
    for text, finish in ((payload, "length"), ("malformed", "stop")):
        runner = SimpleNamespace(send=lambda *args, text=text, finish=finish: (text, finish, {}))
        with pytest.raises(vision.BadDraft):
            fast.infer(runner, b"fake", "MCQ", False)

def test_correct_key_with_flawed_reasoning_is_held():
    from app.api.v1.endpoints import tutor_quality

    row={"type":"MCQ","printed_answer":"2"}
    clean=sample("2")
    bad=sample("2")
    bad.steps=["The work function is 0.29 eV. Wait, calculation error.", "Thus option 2."]
    assert hybrid.assess(row,[clean,bad]) is None
    assert tutor_quality.gate(row,[clean,bad])=="uncertain_derivation"
    bad.steps=["This gives the red line.", "Therefore option (4)."]
    assert tutor_quality.gate(row,[bad,clean])=="conflicting_options"
    bad.steps=["The answer is two."]
    assert tutor_quality.gate(row,[clean,bad])=="incomplete_explanation"
    assert tutor_quality.gate(row,[clean,clean]) is None


@pytest.mark.parametrize(("statement","bad"),[
    ("1.265e-19 J = 0.8 eV",False),
    ("1.266e-15 J = 0.8 eV",True),
    ("1.6 × 10⁻¹⁹ J = 1 eV",False),
    ("3 eV = 4.8×10^−18 J",True),
    ("4 eV = 6.4×10^{-19} J",False),
    ("The units are J and eV",False),
    ("1 eV = 1.602176634e-19 J",False),
    ("1 eV = 1.6e-999999999 J",False),
])
def test_energy_gate(statement,bad):
    from app.api.v1.endpoints.tutor_quality import bad_conversion
    assert bad_conversion(statement)==bad

