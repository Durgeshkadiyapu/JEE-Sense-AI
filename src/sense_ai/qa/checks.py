"""Independent automated checks over extraction output (REV27.13 questions.json schema).

These checks are deliberately separate from the extractor: they look for defects the extractor
itself reported as CLEAN. A passing check is NOT proof of correctness; it only rules out one
known failure class. Every result is named so a tier can cite exactly what was checked.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

OPTION_TYPES = {"MCQ", "MATCH_LIST", "ASSERTION_REASON"}
_NUMERIC = re.compile(r"^-?\d+(?:\.\d+)?$")
_Q_PREFIX = re.compile(r"^\s*Q\s*\d+\s*\.\s*")
# page furniture seen in MathonGo papers: promo line, running headers, shift headers
_FURNITURE = re.compile(
    r"(?:mathongo|Join the Most Relevant|"
    r"(?m:^\s*JEE Main Previous Year Paper\s*$)|(?m:^\s*Question Paper\s*$)|"
    r"JEE Main\s+20\d\d\s*\(|(?<!\d)20\d\d\s*\(\s*\d{1,2}\s+[A-Za-z]{3}\s+Shift)",
    re.I,
)
_DOUBLE_SPACE_GAP = re.compile(r"[A-Za-z,.:;]\s{2,}[A-Za-z]")
_ORPHAN_LINE = re.compile(r"^\s*[A-Za-z0-9\u0370-\u03ff\u2200-\u22ff+\-=]{1,2}\s*$")

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # PASS | FAIL | WARN
    detail: str = ""


@dataclass
class PaperVerdict:
    key_alignment: str  # ALIGNED_TYPE_CHECK_PASSED | SUSPECT
    numbering_ok: bool
    key_count: int
    question_count: int
    mismatched_questions: list[int] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _stem(q: dict) -> str:
    return " ".join(_Q_PREFIX.sub("", q.get("text", "") or "").split())


def expects_options(q: dict) -> bool:
    return q.get("type") in OPTION_TYPES or len(q.get("options") or []) >= 2


def check_key_type(q: dict, key: str | None) -> CheckResult:
    """The key value must be a possible answer for this question's printed form."""
    if key is None:
        return CheckResult("key_type_consistency", FAIL, "no answer-key entry for this question number")
    key = str(key).strip()
    if expects_options(q):
        if key in {"1", "2", "3", "4"}:
            return CheckResult("key_type_consistency", PASS)
        return CheckResult("key_type_consistency", FAIL, f"question has options but key is {key!r} (not 1-4)")
    if _NUMERIC.match(key):
        return CheckResult("key_type_consistency", PASS)
    return CheckResult("key_type_consistency", FAIL, f"numerical question but key is {key!r}")


def check_stem(q: dict) -> CheckResult:
    s = _stem(q)
    alnum = len(re.sub(r"[^A-Za-z0-9]", "", s))
    if _FURNITURE.search(q.get("text", "") or ""):
        return CheckResult("stem_sanity", FAIL, "page header/footer text found inside the question text")
    if alnum < 3:
        return CheckResult("stem_sanity", FAIL, "stem is empty: the question is probably image-only")
    if alnum < 12:
        return CheckResult("stem_sanity", WARN, f"very short stem: {s[:40]!r}")
    return CheckResult("stem_sanity", PASS)


def check_options(q: dict) -> CheckResult:
    opts = q.get("options") or []
    if q.get("type") == "NUMERICAL" and opts:
        return CheckResult("options_complete", FAIL, "numerical question has option-like entries")
    if q.get("type") in OPTION_TYPES or len(opts) >= 2:
        labels = [str(o.get("label")) for o in opts]
        if len(opts) != 4 or labels != ["1", "2", "3", "4"]:
            return CheckResult("options_complete", FAIL, f"expected options 1-4, got labels {labels}")
        for o in opts:
            if _FURNITURE.search(o.get("text", "") or ""):
                return CheckResult("options_complete", FAIL, f"page furniture inside option {o.get('label')}")
        if any(o.get("visual_only") or not (o.get("text") or "").strip() for o in opts):
            return CheckResult("options_complete", WARN, "one or more options are visual-only (needs the image)")
        return CheckResult("options_complete", PASS)
    if opts:
        return CheckResult("options_complete", FAIL, "numerical question has option-like entries")
    return CheckResult("options_complete", PASS)


def check_math_displacement(q: dict) -> CheckResult:
    """Heuristic for inline symbols pushed out of their sentence (e.g. 'negative  direction ... z')."""
    t = _Q_PREFIX.sub("", q.get("text", "") or "")
    lines = t.split("\n")
    orphan = [ln.strip() for ln in lines[1:] if _ORPHAN_LINE.match(ln)]
    gap = _DOUBLE_SPACE_GAP.search(t)
    if orphan or gap:
        why = []
        if orphan:
            why.append(f"orphan symbol line(s) {orphan[:3]}")
        if gap:
            why.append("double-space gap inside a sentence")
        return CheckResult("math_text_displacement", WARN, "; ".join(why))
    return CheckResult("math_text_displacement", PASS)


def check_formula_free(q: dict) -> CheckResult:
    n = len(q.get("formula_regions") or []) + len(q.get("math_evidence") or [])
    if n:
        return CheckResult("formula_free", WARN, f"{n} formula region(s): text is native-text linearization, unverified")
    return CheckResult("formula_free", PASS)


def check_extractor_quality(q: dict) -> CheckResult:
    ql = q.get("quality") or {}
    if ql.get("status") == "CLEAN":
        return CheckResult("extractor_quality", PASS)
    return CheckResult("extractor_quality", WARN, f"extractor flagged: {ql.get('flags')}")


def check_figure(q: dict) -> CheckResult:
    v = q.get("visual") or {}
    if v.get("embedded_images") or v.get("visual_region_count"):
        return CheckResult("figure_present", WARN, "figure/diagram detected: image required")
    return CheckResult("figure_present", PASS)


QUESTION_CHECKS = (check_stem, check_options, check_math_displacement, check_formula_free, check_extractor_quality, check_figure)


def evaluate_question(q: dict, key: str | None) -> list[CheckResult]:
    return [check_key_type(q, key)] + [c(q) for c in QUESTION_CHECKS]


def evaluate_paper(questions: list[dict], key_entries: list[dict]) -> PaperVerdict:
    keys = {int(e["question_number"]): str(e["answer"]) for e in key_entries}
    nums = [q["question_number"] for q in questions]
    numbering_ok = nums == list(range(1, len(nums) + 1))
    bad = [q["question_number"] for q in questions if check_key_type(q, keys.get(q["question_number"])).status == FAIL]
    notes = []
    if not numbering_ok:
        notes.append("question numbers are not contiguous 1..N")
    if len(keys) != len(questions):
        notes.append(f"key entries ({len(keys)}) != questions ({len(questions)})")
    suspect = bool(bad) or len(keys) != len(questions) or not numbering_ok
    if bad:
        notes.append("key values incompatible with printed question types: the key may follow a different question order")
    return PaperVerdict("SUSPECT" if suspect else "ALIGNED_TYPE_CHECK_PASSED", numbering_ok, len(keys), len(questions), bad, notes)
