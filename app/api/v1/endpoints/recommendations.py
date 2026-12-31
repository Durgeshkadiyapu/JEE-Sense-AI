"""Optional fresh practice. Recommendations never replace scheduled checks."""
from collections import defaultdict
from functools import lru_cache
import json

from . import revision

# Original exercises use a small table of offline BGE cosine similarities.
# Keep the private dense backend available to installations that supply it.
ORIGINAL_INDEX = None
MAX_BOOST = 0.03


def preview_index(pool):
    from app.preview_bank import ROOT, variants
    raw = json.loads((ROOT / "app/original_neighbors.json").read_text("utf8"))
    scores = raw["scores"]
    chapters = defaultdict(set)
    records = {}
    for rid, _, _, _, _, cid, family, *_ in variants():
        chapters[cid].add(rid)
        records[rid] = (pool[rid]["pixel_sha256"], family, cid)
    if raw["model"] != "bge-small-en-v1.5" or set(pool) != set(scores) or set(pool) != set(records):
        raise ValueError("Wrong original exercise index")
    for rid, row in scores.items():
        if set(row) != chapters[records[rid][2]] - {rid} or any(
            not -1 <= value <= 1 or scores[other].get(rid) != value for other,value in row.items()
        ):
            raise ValueError("Invalid original exercise similarity")
    return records, {k:k for k in records}, scores


def chapter_evidence():
    """Normalize rank within each subject so small subjects get the same maximum boost."""
    if ORIGINAL_INDEX is None:
        return {}
    from .student import IMPORTANCE
    groups = defaultdict(list)
    for row in IMPORTANCE["items"]:
        groups[row["subject"]].append(row)
    return {
        r["chapter_id"]: dict(rank=r["rank"], chapters=len(group), share=r["score"],
                              percentile=(len(group) - r["rank"]) / max(1, len(group) - 1),
                              period=IMPORTANCE["period"])
        for group in groups.values() for r in group
    }


def frequency_note(subject, evidence):
    return (f"Historical frequency in {subject} ({evidence['period']}): "
            f"rank {evidence['rank']} of {evidence['chapters']}.")


def scores_for(source,data):
    _,pos,vectors = data
    if isinstance(vectors,dict):
        return vectors[source]
    import numpy as np
    return np.einsum("ij,j->i", vectors, vectors[pos[source]])



@lru_cache(maxsize=2)
def load_data(folder, stamp):
    with (folder / "cohorts.json").open(encoding="utf8") as stream:
        cohorts = json.load(stream)
    import numpy as np
    with np.load(folder / "search.npz", allow_pickle=False) as z:
        if str(z["signature"]) != cohorts["signature"]:
            return None
        vectors = z["E"]
    records = cohorts["records"]
    if vectors.shape != (len(records), 384) or not np.isfinite(vectors).all():
        return None
    return records, {k: i for i, k in enumerate(sorted(records))}, vectors


def resources():
    if ORIGINAL_INDEX is not None:
        return ORIGINAL_INDEX
    from . import mock
    folder = mock.BANK / "search"
    try:
        stamp = tuple((folder / f).stat().st_mtime_ns for f in ("cohorts.json", "search.npz"))
        return load_data(folder, stamp)
    except (OSError, ValueError, ImportError, KeyError):
        return None


def valid(pool, labels, records):
    return {k: cid for k, cid in labels.items() if k in records and cid > 0
            and records[k][2] == cid and records[k][0] == pool[k]["pixel_sha256"]}


def choose(source, eligible, data):
    _,pos,_ = data
    sims = scores_for(source,data)
    return max(sorted(eligible), key=lambda k: float(sims[pos[k]]))


def priorities(history,signals=None):
    # Shrink small samples toward 50%. Halve the weight every six fresh answers.
    ranked = []
    for cid, events in history.items():
        recent = events[-12:][::-1]
        if not any(wrong for _, wrong in recent[:2]):
            continue
        weights = [2 ** (-i / 6) for i in range(len(recent))]
        risk = (1 + sum(w for w, (_, wrong) in zip(weights, recent) if wrong)) / (2 + sum(weights))
        source = next(k for k, wrong in recent if wrong)
        ranked.append((risk, cid, source))
    signals = signals or {}
    return sorted(ranked, key=lambda r:(r[0]+MAX_BOOST*signals.get(r[1],0),r[0],r[1]), reverse=True)


def report(db, owner, ctx=None, history_rows=None):
    now = revision.now()
    if db.execute("""SELECT 1 FROM timed_exam t JOIN practice_state s ON s.id=t.id
                      WHERE s.owner=? AND t.ended IS NULL AND t.deadline>?""", (owner, now)).fetchone():
        return dict(status="exam", items=[], stats=None)
    data = resources()
    if data is None:
        return dict(status="unavailable", items=[], stats=None)
    records, _, _ = data
    pool, chapters, labels = ctx or revision.context()
    labels = valid(pool, labels, records)
    seen, pixels, families, skills = set(), set(), set(), set()
    events = defaultdict(list)
    stats = dict(started=0, answered=0, correct=0, skipped=0, unfinished=0,
                 returned=0, mature=0)
    launches = []
    if history_rows is None:
        sessions = db.execute("""SELECT a.rows,a.result,t.day,s.updated,s.rowid
            FROM practice_state s JOIN attempts a ON s.id=a.id
            LEFT JOIN review_tasks t ON t.child=a.id WHERE s.owner=? ORDER BY s.rowid""", (owner,))
        history_rows = ((json.loads(raw), json.loads(result) if result else None, day, updated, seq)
                        for raw, result, day, updated, seq in sessions)
    for rows, result, day, updated, seq in history_rows:
        scores = result["questions"] if result else [None]*len(rows)
        for row, score in zip(rows, scores, strict=True):
            k = row["record_id"]
            pixel = row["pixel_sha256"]
            family = records[k][1] if k in records else k
            pack = revision.pack_item(row)
            skill = (pack["chapter"], pack["family"]) if pack else None
            fresh = k not in seen and pixel not in pixels and family not in families and skill not in skills
            seen.add(k)
            pixels.add(pixel)
            families.add(family)
            if skill:
                skills.add(skill)
            if score and score["record_id"] != k:
                raise ValueError("Mismatched result order")
            if "recommendation_v1" in row:
                launches.append(row["recommendation_v1"]["started"])
                stats["started"] += 1
                if score is None:
                    stats["unfinished"] += 1
                elif score["marks"] == 0:
                    stats["skipped"] += 1
                else:
                    stats["answered"] += 1
                    stats["correct"] += int(score["marks"] == 4)
            if (fresh and score and score["marks"] and day != 0 and k in labels
                    and revision.matches(row, pool)):
                events[labels[k]].append((str(updated), seq, k, score["marks"] < 0))
    # A return is another recommendation launch 24h to seven days later.
    for i, start in enumerate(launches):
        if now-start >= 7*86400:
            stats["mature"] += 1
            stats["returned"] += int(any(86400 <= t-start <= 7*86400 for t in launches[i+1:]))
    # Questions from one submission share the timestamp and sequence.
    # Preserve their stored order instead of using the record ID as a tie-breaker.
    history = {
        c: [(k, wrong) for _, _, k, wrong in sorted(v, key=lambda event: event[:2])]
        for c, v in events.items()
    }
    items = []
    from . import mock, student
    prefs = student.profile(db,owner) if mock.sealed() else None
    if prefs and prefs["level"] in ("11", "12"):
        history = {c: [(k, wrong) for k, wrong in events_for_chapter
                       if pool[k]["study_level"] == prefs["level"]]
                   for c, events_for_chapter in history.items()}
    evidence = chapter_evidence()
    signals = {cid: row["percentile"] for cid, row in evidence.items()}
    ranked = priorities(history, signals)
    for _, cid, source in ranked:
        eligible = []
        for k, c in labels.items():
            if prefs and (pool[k]["subject"] not in prefs["subjects"] or not mock.can_practise(pool[k],prefs.get("level"))):
                continue
            if (c != cid or k in seen or pool[k]["pixel_sha256"] in pixels
                    or records[k][1] in families or revision.pack_item(pool[k])):
                continue
            eligible.append(k)
        # A chapter with just one template can offer a new numerical variant.
        # Keep variant retries out of the first-encounter history above.
        variant = False
        if not eligible and ORIGINAL_INDEX is not None and not prefs:
            eligible = [k for k,c in labels.items() if c == cid and k not in seen
                        and pool[k]["pixel_sha256"] not in pixels]
            variant = True
        if not eligible:
            continue
        k = choose(source, eligible, data)
        recent = history[cid][-12:]
        items.append(dict(rid=k, chapter=chapters[cid]["name"], subject=pool[k]["subject"],
                          total=len(recent), missed=sum(wrong for _,wrong in recent)))
        if ORIGINAL_INDEX is not None:
            items[-1].update(variant=variant, method="bge-small-en-v1.5")
            if prefs:
                reason = "Matched to a recent mistake using topic and wording."
                if cid in evidence:
                    reason += " " + frequency_note(pool[k]["subject"], evidence[cid])
                items[-1].update(level=pool[k]["study_level"], chapter_id=cid,
                                 similarity=scores_for(source,data)[k],
                                 priority_boost=round(MAX_BOOST*signals.get(cid,0),6),
                                 importance=evidence.get(cid), reason=reason)
        families.add(records[k][1])
        pixels.add(pool[k]["pixel_sha256"])
        if len(items) == 3:
            break
    state = "ready" if items else "exhausted" if ranked else "empty"
    return dict(status=state, items=items, stats=stats)

