"""Development check for chapter retrieval on the practice set, without a provider or DB."""
import json
from app.api.v1.endpoints.library_search import Index, stem
from app.bank525 import rank_practice, ROOT
from scripts.original_search_cases import PRACTICE, UNAVAILABLE, PROBES, CHECK, FINAL

CASES = {
    "counting functions between sets": 1,
    "nonreal solutions of a quadratic": 2,
    "matrix determinant": 3,
    "permutations with restrictions": 4,
    "coefficient in binomial expansion": 5,
    "geometric sequence sum": 6,
    "differentiating a function at a point": 7,
    "area under curve using integrals": 8,
    "separable differential equation": 9,
    "vector projection onto a line": 12,
    "conditional probability of rolling dice": 13,
    "trig identities with cotangent": 14,
    "converting measurement units": 15,
    "speed of a boat in river": 16,
    "forces on an accelerating block": 17,
    "rotating pulley moment of inertia": 19,
    "gravity inside a planet": 20,
    "density of a floating object": 21,
    "gas expansion work on PV graph": 22,
    "beats in sound waves": 24,
    "torque on a magnetic loop": 27,
    "transformers and changing flux": 28,
    "image formation by lenses": 30,
    "photoelectric stopping potential": 31,
    "empirical formula from mass": 35,
    "number of electrons in subshell": 36,
    "bond order of molecule": 37,
    "enthalpy change in reaction": 38,
    "osmotic pressure of solutions": 39,
    "acid buffer and pH": 40,
    "electrolysis metal deposited": 41,
    "rate constant temperature dependence": 42,
    "periodic trends in radius": 43,
    "coordination isomers": 46,
    "elimination in organic halides": 50,
    "amino acids in a peptide": 53,
}


def run():
    questions = json.loads((ROOT/"manifest.json").read_bytes())["questions"]
    rows = {q["rid"]:q for q in questions if q["section"]=="practice"}
    ids = tuple(sorted(rows))
    chapter = {rid:r["cid"] for rid,r in rows.items()}
    titles = {r["chapter"]:r["cid"] for r in rows.values()}
    index = Index(ids,[stem(" ".join(rows[k][f] for f in ("chapter","topic","stem"))) for k in ids])
    for group,cases in [("Chapter names",titles),("Student queries",CASES)]:
        for mode in ("bm25","semantic","hybrid"):
            scores = []
            for query,cid in cases.items():
                results,used = rank_practice(index,query,set(ids),mode)
                ranks=[i+1 for i,k in enumerate(results) if chapter[k]==cid]
                scores.append(min(ranks,default=999))
            print(group,mode,len(scores),"Top 1",scores.count(1),"Top 3",sum(r<=3 for r in scores))

    for name, cases in [
        ("Practice topics", {**PRACTICE, **dict.fromkeys(UNAVAILABLE, "")}),
        ("Follow-up", PROBES),
        ("Later check", CHECK),
        ("Final internal check", FINAL),
        ("Exercise titles", {r["topic"]: r["uid"] for r in rows.values()}),
    ]:
        hits = top_three = missing = passed = total = 0
        for query, expected in cases.items():
            results, _ = rank_practice(index, query, set(ids), "hybrid")
            returned = [rows[k]["uid"] for k in results]
            if not expected:
                missing += 1
                passed += int(not returned)
            else:
                total += 1
                hits += int(bool(returned) and returned[0] in expected.split())
                top_three += int(bool(set(returned[:3]) & set(expected.split())))
        print(f"{name}: top 1 {hits}/{total}, top 3 {top_three}/{total}", end="")
        print(f", correctly empty {passed}/{missing}" if missing else "")


if __name__=="__main__":
    run()
