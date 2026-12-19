"""Frozen blind benchmark of uncached approved questions. Isolated from student data."""

import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from app.api.v1.endpoints import coaching, hybrid, mock, revision

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/tutor-benchmark"
MANIFEST = OUT / "sample.json"
SEED = 762043
PRIOR = {
    "22aac175f7b9b128-Q084",
    "2be76117abbb526c-Q085",
    "42b3cce9ae5d4094-Q022",
    "fd67d4e62a166138-Q022",
    "fd67d4e62a166138-Q051",
    "fd67d4e62a166138-Q055",
    "e69031676f2822c3-Q004",
}


def freeze():
    OUT.mkdir(exist_ok=True, parents=True)
    pool, _chapters, labels = mock.study_context()
    families = json.loads((mock.BANK / "search/cohorts.json").read_text("utf8"))["records"]
    if MANIFEST.exists():
        data = json.loads(MANIFEST.read_text("utf8"))
    else:
        rng = random.Random(SEED)
        blocked = (
            PRIOR | set(revision.SOLUTION_CHECKS) | set(revision.PACK) | set(coaching.EXCLUSIONS)
        )
        seen = {families[k][1] for k in blocked if k in families}
        eligible = [
            k
            for k in sorted(pool)
            if k in labels
            and families[k][1] not in seen
            and families[k][0] == pool[k]["pixel_sha256"]
            and k not in blocked
            and hybrid.eligible(pool[k])
        ]

        def group(k):
            row = pool[k]
            return row["subject"], row["type"]

        counts = Counter(map(group, eligible))
        quotas = {g: 100 * n // len(eligible) for g, n in counts.items()}
        for g in sorted(counts, key=lambda g: -(100 * counts[g] % len(eligible)))[
            : 100 - sum(quotas.values())
        ]:
            quotas[g] += 1
        rng.shuffle(eligible)
        data = []
        for k in eligible:
            row = pool[k]
            family = families[k][1]
            if family in seen or not quotas[group(k)]:
                continue
            seen.add(family)
            quotas[group(k)] -= 1
            data.append(
                {
                    **{
                        f: row[f]
                        for f in (
                            "record_id",
                            "paper",
                            "paper_sha256",
                            "question_number",
                            "pixel_sha256",
                            "subject",
                            "type",
                            "question_pixels",
                        )
                    },
                    "chapter": labels[k],
                    "family": family,
                    "binding": hybrid.identity(row),
                }
            )
        assert len(data) == 100
        with MANIFEST.open("x", encoding="utf8") as f:
            json.dump(data, f, indent=2)
    assert (
        len(data)
        == len({r["family"] for r in data})
        == len({r["pixel_sha256"] for r in data})
        == 100
    )
    for r in data:
        row = pool[r["record_id"]]
        assert hybrid.identity(row) == r["binding"]
        assert all(
            r[f] == row[f]
            for f in (
                "subject",
                "paper",
                "paper_sha256",
                "pixel_sha256",
                "type",
                "question_number",
                "question_pixels",
            )
        )
    return data


if __name__ == "__main__":
    data = freeze()
    print(
        hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        Counter((r["subject"], r["type"]) for r in data),
        len({r["paper"] for r in data}),
        len({r["chapter"] for r in data}),
        sum(r["chapter"] > 100 for r in data),
    )
