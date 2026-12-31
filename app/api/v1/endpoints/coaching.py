"""Local, evidence-bound support. Topic prompts are not worked derivations."""

import json
from pathlib import Path

from . import recommendations, revision

HERE = Path(__file__).parent
EXCLUSIONS = json.loads((HERE / "tutor_exclusions.json").read_text("utf8"))
CONCEPTS = {}
for line in (HERE / "concepts.txt").read_text("utf-8-sig").splitlines():
    cid, question, correct, wrong, reason = line.split("|")
    CONCEPTS[int(cid)] = (question, correct, wrong, reason)
STRATEGIES = {
    int(k): v for k, v in json.loads((HERE / "study_strategies.json").read_text("utf8")).items()
}
CUE_FILE = HERE / "tutor_cues.json"
CUES = json.loads(CUE_FILE.read_text("utf8")) if CUE_FILE.exists() else {}

PROMPTS = {
    "negative": "Read the whole clause containing this word. Mark exactly which condition it negates before comparing choices.",
    "rounding": "Check the requested precision. Keep the extra digits until the last calculation.",
    "matching": "Write one row for each item. Eliminate combinations that conflict with a known pair.",
    "claims": "Evaluate each claim separately. If a causal link is asked for, test that link as a separate claim.",
    "extreme": "Identify the quantity being compared. Include any endpoints allowed by the conditions.",
    "ratio": "Label the reference quantity and the order of comparison. Use consistent units.",
    "count": "Identify what the number refers to and distinguish separate cases from duplicates.",
    "change": "Label the initial and final states. Check which quantities are held fixed.",
    "ordering": "Read what is being ordered and the direction of comparison.",
    "figure": "Compare the diagram or graph with the written conditions. Check labels and scales.",
    "constraint": "Copy the condition containing this word before simplifying. Check it again on the final result.",
}


def matches(item, row):
    return (item.get("paper"), item.get("image")) == (
        row.get("paper_sha256"),
        row.get("pixel_sha256"),
    )


def cue_for(row):
    cue = CUES.get(row["record_id"])
    if cue and matches(cue, row):
        return {"text": cue["text"], "region": cue["region"], "action": PROMPTS[cue["kind"]]}
    return None


def supplemental(pool, decisions):
    topics = {}
    for item in decisions:
        cid = item.get("supplemental_id")
        rid = item["record_id"]
        if (
            item["status"] == "outside_syllabus"
            and cid in CONCEPTS
            and cid >= 101
            and rid in pool
            and all(
                item[k] == pool[rid].get(k)
                for k in ("paper", "subject", "pixel_sha256", "paper_sha256", "printed_answer")
            )
        ):
            topics[rid] = (cid, item["supplemental_chapter"])
    return topics


def general_guide(row, cid, title):
    question, correct, distractor, why = CONCEPTS[cid]
    index = sum(row["record_id"].encode()) % 2
    cue = cue_for(row)
    check = (
        "Check the quantity, sign and required answer format before entering the number."
        if row["type"] == "NUMERICAL"
        else "Apply the condition to all four printed options. Enter the option number."
    )
    strategy = STRATEGIES.get(
        cid, "Review this idea from the topic before solving the original problem. " + question
    )
    start = (
        cue["action"]
        if cue
        else "Read the full printed question. Separate the given facts from what you need to find."
    )
    return {
        "title": title,
        "hint": strategy,
        "checkpoint": question,
        "choices": [distractor, correct] if index else [correct, distractor],
        "index": index,
        "reason": why,
        "steps": [start, strategy, check],
        "follow_up": [question, why],
    }


def material(row, ctx, custom, stage):
    pool, chapters, labels = ctx
    rid = row["record_id"]
    cid = labels.get(rid)
    if not cid or cid not in chapters or cid not in CONCEPTS or not revision.matches(row, pool):
        return {
            "scope": "general",
            "title": "Read the original",
            "hint": "Check the requested quantity and any restrictions.",
        }, None
    topic = chapters[cid]["name"]
    if custom and "hints" in custom:
        # The checkpoint is still chapter-level. Avoid leaking the worked solution.
        guide = general_guide(row,cid,topic)
        guide.update(title=custom["topic"],hint=custom["hints"][0],steps=custom["hints"])
        out = {k: guide[k] for k in ("title","hint","checkpoint","choices")}
        out.update(scope="question",chapter_id=cid,chapter=topic,syllabus=True,checkpoint_scope="chapter")
        if stage == "steps":
            out.update(steps=guide["steps"], follow_up=guide["follow_up"])
        return out,guide
    guide = custom or general_guide(row, cid, topic)
    scope = "question" if custom else "chapter"
    out = {k: guide[k] for k in ("title", "hint", "checkpoint", "choices")}
    out.update(
        scope=scope, chapter_id=cid, chapter=topic, syllabus=cid < 101, checkpoint_scope=scope
    )
    cue = cue_for(row)
    if cue:
        out.update(cue=cue, region=cue["region"])
    if custom:
        out.update(region=guide["region"], options=guide["options"], size=guide["size"])
    if stage == "steps":
        out.update(steps=guide["steps"], follow_up=guide["follow_up"])
    return out, guide


def related(row, ctx, exclude):
    """Within-topic neighbours. An example is never the answer to the current item."""
    data = recommendations.resources()
    if data is None:
        return []
    records, pos, vectors = data
    pool, chapters, labels = ctx
    rid = row["record_id"]
    cid = labels.get(rid)
    if rid in EXCLUSIONS or not cid or rid not in records or records[rid][0] != row["pixel_sha256"]:
        return []
    blocked = {records[k][1] for k in exclude if k in records}
    candidates = [
        k
        for k, c in labels.items()
        if c == cid
        and k in records
        and pool[k].get("session_set", "practice") == "practice"
        and k not in EXCLUSIONS
        and records[k][0] == pool[k]["pixel_sha256"]
        and pool[k]["subject"] == row["subject"]
        and pool[k].get("study_level") == row.get("study_level")
        and k not in exclude
        and records[k][1] not in blocked
    ]
    if not candidates:
        return []
    scores = recommendations.scores_for(rid, data)
    result = []
    for k in sorted(candidates, key=lambda k: (-scores[pos[k]], k)):
        if records[k][1] in blocked or scores[pos[k]] <= 0:
            continue
        r = pool[k]
        result.append(
            {
                "record_id": k,
                "paper": r["paper"],
                "question_number": r["question_number"],
                "chapter": chapters[cid]["name"],
                "worked": bool(revision.worked_solution(r)),
            }
        )
        blocked.add(records[k][1])
        if len(result) == 3:
            break
    return result
