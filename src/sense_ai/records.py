"""Question record schema (sense.question.v1), trust tiers and validator.

Tiers
  T0  evidence only: no reliable text (e.g. image-only stem). Show the source crop.
  T1  machine-reconstructed text, unverified. Show the source crop; text is for search only.
  T2  passes every automated check (no math/figure/flags). Text may be shown beside the crop.
  T3  human-verified. Requires a named reviewer, a timestamp and the fields they verified.
  INVALID  reserved for records the validator rejects.

A record can only claim a tier its evidence supports; the validator re-derives what it can.
Check names must come from CHECK_REGISTRY, so a record cannot be 'verified' by citing made-up checks.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA_VERSION = "sense.question.v1"
TIERS = ("T0", "T1", "T2", "T3", "INVALID")
CHECK_STATUSES = ("PASS", "WARN", "FAIL")
ANSWER_STATUSES = ("TYPE_OK", "TYPE_MISMATCH", "MISSING", "PAPER_SUSPECT")
CHECK_REGISTRY = (
    "key_type_consistency", "stem_sanity", "options_complete", "math_text_displacement",
    "formula_free", "extractor_quality", "figure_present",
)
T2_REQUIRED = frozenset(CHECK_REGISTRY)
T3_REQUIRED_FIELDS = frozenset({"stem", "options", "answer"})
_SHA = re.compile(r"^[0-9a-f]{64}$")
OPTION_TYPES = {"MCQ", "MATCH_LIST", "ASSERTION_REASON"}


def derive_tier(checks: list[dict], answer_status: str, human_verified: bool = False) -> tuple[str, list[str]]:
    """Return (tier, reasons). Never returns T3 unless a human verification is supplied."""
    by = {c["name"]: c["status"] for c in checks}
    reasons: list[str] = []
    if human_verified:
        return "T3", ["human verification recorded"]
    if by.get("stem_sanity") == "FAIL" or by.get("options_complete") == "FAIL":
        reasons.append("no reliable text (stem or options failed): evidence image only")
        return "T0", reasons
    not_pass = sorted(n for n in T2_REQUIRED if by.get(n) != "PASS")
    if not_pass:
        return "T1", [f"{n}={by.get(n, 'MISSING')}" for n in not_pass]
    if answer_status != "TYPE_OK":
        return "T1", [f"answer_status={answer_status}"]
    return "T2", ["all automated checks passed"]


def display_mode(tier: str) -> str:
    return "text_and_image" if tier in ("T2", "T3") else "image_only"


def answer_publishable(tier: str, answer_status: str, answer_human_verified: bool = False) -> bool:
    """The answer may be shown only if its type matches AND the paper's key alignment is not suspect."""
    return answer_human_verified or answer_status == "TYPE_OK"


def validate_record(r: dict) -> list[str]:
    err: list[str] = []
    g = r.get
    if g("schema_version") != SCHEMA_VERSION:
        err.append(f"schema_version must be {SCHEMA_VERSION!r}")
    if not g("record_id"):
        err.append("record_id required")
    src = g("source") or {}
    if not _SHA.match(str(src.get("sha256", ""))):
        err.append("source.sha256 must be 64 lowercase hex chars")
    pages = src.get("pages")
    if not (isinstance(pages, list) and len(pages) == 2 and all(isinstance(p, int) and p >= 1 for p in pages) and pages[1] >= pages[0]):
        err.append("source.pages must be [start>=1, end>=start]")
    tier = g("tier")
    if tier not in TIERS:
        err.append(f"tier must be one of {TIERS}")
        return err
    checks = g("checks")
    if not isinstance(checks, list):
        err.append("checks must be a list")
        checks = []
    for c in checks:
        if c.get("name") not in CHECK_REGISTRY:
            err.append(f"unknown check name {c.get('name')!r}")
        if c.get("status") not in CHECK_STATUSES:
            err.append(f"bad check status for {c.get('name')!r}")
    content, answer = g("content") or {}, g("answer") or {}
    if answer.get("status") not in ANSWER_STATUSES:
        err.append(f"answer.status must be one of {ANSWER_STATUSES}")
    if tier in ("T1", "T2", "T3"):
        if not str(content.get("stem_text", "")).strip():
            err.append("content.stem_text must be non-empty for tier T1+")
        if content.get("type") in OPTION_TYPES and len(content.get("options") or []) != 4:
            err.append("option-type question must have 4 options for tier T1+")
    if tier in ("T2", "T3") and not str(answer.get("raw", "")).strip():
        err.append("answer.raw must be non-empty for tier T2+")
    if tier == "T2":
        by = {c.get("name"): c.get("status") for c in checks}
        missing = sorted(n for n in T2_REQUIRED if by.get(n) != "PASS")
        if missing:
            err.append(f"tier T2 requires PASS on all of: not passing {missing}")
        if answer.get("status") != "TYPE_OK":
            err.append("tier T2 requires answer.status == TYPE_OK")
    if tier == "T3":
        hist = (g("review") or {}).get("history") or []
        ok = [h for h in hist if h.get("verdict") == "VERIFIED" and h.get("reviewer") and h.get("timestamp")
              and T3_REQUIRED_FIELDS <= set(h.get("fields_verified") or [])]
        if not ok:
            err.append("tier T3 requires a VERIFIED review with reviewer, timestamp and fields_verified >= stem, options, answer")
    if g("display_mode") != display_mode(tier):
        err.append(f"display_mode must be {display_mode(tier)!r} for tier {tier}")
    return err


def validate_jsonl(path: Path) -> dict:
    seen: set[str] = set()
    bad: list[dict] = []
    n = 0
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        n += 1
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            bad.append({"line": n, "errors": [f"invalid JSON: {e}"]})
            continue
        e = validate_record(r)
        rid = r.get("record_id")
        if rid in seen:
            e.append(f"duplicate record_id {rid}")
        seen.add(rid)
        if e:
            bad.append({"record_id": rid, "errors": e})
    return {"records": n, "invalid": len(bad), "errors": bad[:50]}
