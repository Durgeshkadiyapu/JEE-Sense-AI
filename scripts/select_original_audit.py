"""Select study metadata before reviewing answers. Never write keys into this file."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import random

BANK = Path(__file__).resolve().parents[1] / "app/original525"
FIELDS = ("rid", "uid", "section", "subject", "cid", "stage", "kind", "diagram",
          "graph_choices", "image_hash", "pixel")


def select():
    rows = [{k:q[k] for k in FIELDS}
            for q in json.loads((BANK / "manifest.json").read_bytes())["questions"]]
    chosen = []
    for i, subject in enumerate(("Physics", "Chemistry", "Mathematics")):
        rng = random.Random("original-525-step5-" + subject)
        pool = sorted((r for r in rows if r["subject"] == subject), key=lambda r:r["rid"])
        graph = [r for r in pool if r["graph_choices"]]
        for _ in range(100000):
            sample, used = graph[:], {r["cid"] for r in graph}
            strata = Counter(["practice"] * 4 + [f"mock-{n}" for n in range(1, 6)] + [f"mock-{1+2*i}"])
            strata.subtract(r["section"] for r in graph)
            for section in strata.elements():
                candidates = [r for r in pool if r["section"] == section and r["cid"] not in used]
                if not candidates:
                    break
                pick = rng.choice(candidates)
                sample.append(pick)
                used.add(pick["cid"])
            if (len(sample) == 10 and sum(r["stage"] == "11" for r in sample) == 5
                    and sum(r["kind"] == "NUMERICAL" for r in sample) == 3
                    and sum(bool(r["diagram"]) for r in sample) == 4
                    and any(r["diagram"] and r["kind"] == "NUMERICAL" for r in sample)):
                chosen.extend(sample)
                break
        else:
            raise ValueError(subject)
    for r in chosen:
        if sha256((BANK / (r["uid"]+".png")).read_bytes()).hexdigest() != r["image_hash"]:
            raise ValueError(r["uid"])
    return chosen


if __name__ == "__main__":
    print(json.dumps(select(), indent=2))
