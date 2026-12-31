"""Read the sealed local edition. Only server-side code reads answer-bearing files."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import re
from pathlib import Path

from app.preview_bank import draw

ROOT = Path(__file__).parent / "original525"
MANIFEST = "add7ca208e1dc4f95d1fb4e84bef0308536719f37d2d40ffaf8a158b309a6882"


def require(condition):
    if not condition:
        raise ValueError("Inconsistent JEE Sense Original 525 package")


IMPORTANCE_SHA = "28a31f26329b6ece05a2bb3f5af1f3b221f6ff00966313275fcd460fae6a9ec4"


def load_importance(chapters):
    """Check the historical sample independently of the playable exercise count."""
    raw = (ROOT / "importance.json").read_bytes()
    require(sha256(raw).hexdigest() == IMPORTANCE_SHA)
    snapshot = json.loads(raw)
    items = snapshot["items"]
    require(len(items) == len(chapters) == 54 and {r["chapter_id"] for r in items} == set(chapters))
    require(sum(r["records"] for r in items) == snapshot["records"] == 11125)
    for r in items:
        chapter = chapters[r["chapter_id"]]
        require((r["name"], r["subject"]) == (chapter["name"], chapter["subject"]))
        require(0 <= r["score"] <= 1 and r["records"] >= 0)
    for subject in {r["subject"] for r in items}:
        group = [r for r in items if r["subject"] == subject]
        require(abs(sum(r["score"] for r in group) - 1) < 1e-10)
        require(all(r["rank"] == 1 + sum(s["score"] > r["score"] for s in group) for r in group))
    return snapshot


def build(bank):
    raw = (ROOT / "manifest.json").read_bytes()
    require(sha256(raw).hexdigest() == MANIFEST)
    meta = json.loads(raw)
    scores = (ROOT / "scores.json").read_bytes()
    require(sha256(scores).hexdigest() == meta["scores_sha256"])
    bank.mkdir(parents=True, exist_ok=True)
    pool, layouts, solutions, chapters, index = {}, {}, {}, [], []
    keys = {}
    for q in meta["questions"]:
        rid, uid, key = q["rid"], q["uid"], q["key"]
        require(rid in {"sense-original-v1-" + uid, "sense-original-v2-" + uid} and rid not in pool)
        choice = q["kind"] == "MCQ"
        require(len(q["choices"]) == len(q["layout"]["options"]) == (4 if choice else 0))
        require(key in ("1","2","3","4") if choice else key.isdigit())
        png = (ROOT / (uid + ".png")).read_bytes()
        require(sha256(png).hexdigest() == q["image_hash"])
        image, label = rid+".png", rid+"-key.png"
        (bank / image).write_bytes(png)
        if (choice,key) not in keys:
            _, key_box = draw(bank / label, [("Correct option: " if choice else "Answer: ") + key])
            keys[choice,key] = (bank / label).read_bytes(), key_box
        else:
            payload,key_box = keys[choice,key]
            (bank / label).write_bytes(payload)
        common = dict(record_id=rid, subject=q["subject"], printed_answer=key,
                      pixel_sha256=q["pixel"], paper_sha256=q["sha"])
        section = q["section"]
        paper = "Original practice" if section == "practice" else "Original mock "+section[-1]
        pool[rid] = dict(**common, type=q["kind"], image=image, key_image=label,
                         question_pixels=[0,0,1190,q["layout"]["height"]], key_pixels=key_box,
                         question_number=q["number"], paper=paper, page=1, key_page=1,
                         original_family=uid, session_set=section, study_level=q["stage"],
                         diagram=q["diagram"])
        layouts[rid] = dict(image=q["pixel"], paper=q["sha"], key=sha256((bank/label).read_bytes()).hexdigest(),
                            options=q["layout"]["options"], hints=q["hints"], topic=q["topic"],
                            prompt=dict(stem=q["stem"], choices=q["choices"], diagram=q["diagram"],
                                        graph_choices=q["graph_choices"],
                                        prompt_height=(min(b[1] for b in q["layout"]["options"]) - 4
                                                       if choice and q["diagram"] and not q["graph_choices"]
                                                       else None)))
        solutions[rid] = (q["pixel"], q["sha"], key, q["solution"])
        chapters.append(json.dumps(dict(**common,chapter_id=q["cid"],status="verified")))
        index.append(json.dumps(dict(record_id=rid,content=dict(
            stem_text=" ".join((q["chapter"],q["topic"],q["stem"]))))))
    require(len(pool) == len({r["pixel_sha256"] for r in pool.values()}) == 525)
    require(Counter(r["session_set"] for r in pool.values()) ==
            {"practice":150, **{f"mock-{n}":75 for n in range(1,6)}})
    require(set(search_table()[0]) == {k for k,v in pool.items() if v["session_set"] == "practice"})
    (bank/"chapter_index.jsonl").write_text("\n".join(chapters), encoding="utf8")
    (bank.parent/"records.jsonl").write_text("\n".join(index), encoding="utf8")
    return pool,layouts,solutions


def preview_index(pool, labels):
    raw = json.loads((ROOT/"scores.json").read_text("utf8"))
    scores = raw["scores"]
    require(raw["model"] == "bge-small-en-v1.5" and set(scores) == set(pool) == set(labels))
    require(len(set(labels.values())) == 54)
    records = {}
    for rid, r in pool.items():
        chapter = labels[rid]
        records[rid] = (r["pixel_sha256"],r["original_family"],chapter)
        require(set(scores[rid]) == {k for k,c in labels.items() if c == chapter and k != rid})
        require(all(-1 <= v <= 1 and scores[k].get(rid) == v for k,v in scores[rid].items()))
    return records, {k:k for k in pool}, scores


SEARCH = "3181967ea6ae6e89ef55716d167576389af9f80c845cb80afe0fe3b17ac93ee5"


@lru_cache(maxsize=1)
def search_table():
    raw = (ROOT / "search.json").read_bytes()
    require(sha256(raw).hexdigest() == SEARCH)
    data = json.loads(raw)
    require(data["manifest"] == MANIFEST and data["model"] == "bge-small-en-v1.5")
    ids = data["ids"]
    require(len(set(ids)) == len(ids) == 150)
    # Standardize each term across the fixed practice collection. Keep scores comparable
    # when the user narrows a search to a particular subject, class or bookmarked set.
    scores = {}
    for term, values in data["scores"].items():
        require(len(values) == len(ids))
        mean = sum(values) / len(ids)
        scale = (sum((x-mean)**2 for x in values)/len(ids))**.5
        require(scale > 0)
        scores[term] = tuple((x-mean)/scale for x in values)
    fields = data["fields"]
    require(set(fields) == set(ids) and all(len(v) >= 3 for v in fields.values()))
    return tuple(ids), scores, fields


# Normalise storage and queries the same way. Keep mathematical abbreviations
# (AP, GP, PV, pH, EMF) and spelling variants without replacing scientific terms.
_VARIANTS = {
    "vapor": "vapour", "color": "colour", "center": "centre", "meter": "metre",
    "aluminum": "aluminium", "sulphur": "sulfur", "neutralization": "neutralisation",
    "ionization": "ionisation", "hybridization": "hybridisation", "caliper": "calliper",
    "differentiating": "differentiation", "derivative": "differentiation",
    "nonreal": "imaginary", "trigonometric": "trig", "formulae": "formula",
    "lense": "lens", "radii": "radius",
    "matrice": "matrix", "indice": "index", "restricted": "restriction",
    "convert": "conversion", "converting": "conversion", "deposited": "deposition",
    "ohms": "ohm", "molecular": "molecule", "acidic": "acid", "log": "logarithm",
    "infinity": "infinite", "copper": "cu", "hydrofluoric": "hf", "chart": "graph",
    "plot": "graph", "versus": "vs", "elevator": "lift",
}
_REQUEST = frozenset("""
    give show me get can you help please want need solve practice practise numerical example
    problem topic concept chapter exercise jee main class mcq based question pyq some explain
    tell related about one two try learn test revision answer type 11 12 why vs much
""".split())


def terms_for(text):
    from app.api.v1.endpoints.library_search import tokens
    # Preserve single-letter chemistry blocks that the generic tokenizer drops.
    text = text.lower().replace("co-ordinate", "coordinate")
    text = re.sub(r"\bd\s*-?\s*(?:and|&)\s*f[- ]block\b", "dblock fblock", text)
    text = re.sub(r"\b([pdf])[- ]block\b", r"\1block", text)
    text = re.sub(r"\b([spdf])[- ]electrons?\b", r"\1electron", text)
    words = tokens(text)
    return tuple(_VARIANTS.get(w, w) for w in words if w not in _REQUEST)


@lru_cache(maxsize=1)
def practice_fields():
    """Only practice titles and search tags are loaded. No mock prompts or answers."""
    ids, _, fields = search_table()
    result = {}
    for k in ids:
        normalized = (frozenset(terms_for(t)) for t in fields[k])
        result[k] = tuple(t for t in normalized if t)
    return result


@lru_cache(maxsize=1)
def practice_vocabulary():
    return frozenset().union(*(label for v in practice_fields().values() for label in v))


def rank_practice(index, query, allowed, mode):
    """Rank against the whole practice vocabulary, then honour the caller's filters."""
    from app.api.v1.endpoints.library_search import tokens
    lexical, _ = index.rank(query, allowed, "bm25")
    if mode == "bm25" or not allowed:
        return lexical, "bm25"
    ids, table, _ = search_table()
    phrases = practice_fields()
    wanted = set(terms_for(query))
    if not wanted:
        return [], "bm25"

    raw_terms = tokens(query)
    phrase = " ".join(raw_terms)
    terms = [phrase] if phrase in table else sorted((set(raw_terms) - _REQUEST) & table.keys())
    # An exact named topic must never fall through to an unrelated subject simply
    # because the user filtered out its only practice question.
    chapters = {k for k in ids if wanted == phrases[k][0] or
                (wanted <= {"pblock", "dblock", "fblock"} and wanted <= phrases[k][0])}
    specific = {k for k in ids if any(wanted <= label for label in phrases[k][1:])}
    direct = chapters or (specific if len(wanted) > 1 or len(specific) > 1 else set())
    if direct and not chapters and len(wanted) == 1:
        # Broad requests such as "organic" also match chapters. Two specific
        # exercise tags must not hide other chapters containing the same term.
        direct = direct | {k for k in ids if wanted <= phrases[k][0]}
    if not direct and " and " in query.lower():
        # Only relax a compound request when every part names a known topic.
        parts = [set(terms_for(p)) for p in query.lower().split(" and ")]
        groups = [{k for k in ids if part in phrases[k]} for part in parts]
        if all(groups):
            direct = set.union(*groups)
    if direct:
        allowed = allowed.intersection(direct)
    positions = {k: i for i, k in enumerate(lexical)}
    lookup = {k: i for i, k in enumerate(ids)}
    # Require more than one vague shared word for a multi-word concept.
    surface = {k: set() for k in allowed}
    for token, postings in index.post.items():
        word = _VARIANTS.get(token, token)
        if word in wanted:
            for i, _ in postings:
                if index.ids[i] in surface:
                    surface[index.ids[i]].add(word)
    # Do not promote a familiar generic prefix when a crucial word is
    # absent from the entire catalogue (e.g. an unsupported named theorem).
    unknown = wanted - practice_vocabulary() - index.post.keys()
    # Never lose a formula or dimension qualifier such as CO2 or 3D.
    qualifiers = {word for word in wanted if any(c.isdigit() for c in word)}
    scored = {}
    for k in allowed:
        labels = phrases[k]
        all_tags = frozenset().union(*labels)
        tags = wanted & all_tags
        matched = tags | surface[k]
        coverage = len(matched) / len(wanted)
        affinity = max(len(wanted & t) / len(wanted | t) for t in labels)
        i = lookup[k]
        dense = sum(table[t][i] for t in terms) / len(terms) if terms else 0
        if not direct and coverage < 1:
            shared_phrase = any(len(t & wanted) >= 2 for t in labels)
            if (not qualifiers <= matched or len(matched) < 2 or coverage < .6 or
                    (len(wanted) == 3 and not surface[k] and not shared_phrase) or
                    (unknown and coverage < .75) or
                    (not tags and dense < 1.75)):
                continue
        if mode == "semantic" and terms:
            scored[k] = dense
        else:
            bm = 1 / (1 + positions[k] / 4) if k in positions else 0
            scored[k] = 3 * coverage + affinity + len(tags) / len(wanted) + .55 * bm + .20 * dense
    return sorted(scored, key=lambda k: (-scored[k], k)), mode if terms else "bm25"


def query_scope(query, subject, level):
    """Resolve typed facets, preserving chemistry chapter names and explicit filters."""
    conflict = False
    grade = re.search(r"\bclass\s*(11|12)(?:th)?\b", query, re.I)
    if grade:
        conflict = bool(level and level != grade[1])
        level = grade[1]
        query = query[:grade.start()] + " " + query[grade.end():]
    marker = re.search(r"\b(physics|chemistry|maths?|mathematics)\b", query, re.I)
    if marker:
        selected = marker[1].title()
        if selected in ("Math", "Maths"):
            selected = "Mathematics"
        conflict |= bool(subject and subject != selected)
        subject = selected
        # "Organic chemistry" is a topic, while "chemistry buffer" is a scope.
        if not (selected == "Chemistry" and re.search(
                r"\b(?:organic|inorganic|practical|physical|in)\s+chemistry\b", query, re.I)):
            query = query[:marker.start()] + " " + query[marker.end():]
    query = " ".join(query.strip(" :-").split())
    if subject == "Chemistry" and query.casefold() == "thermodynamics":
        query = "Chemical Thermodynamics"
    return query, subject, level, conflict
