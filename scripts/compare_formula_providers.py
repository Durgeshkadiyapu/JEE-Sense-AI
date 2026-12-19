from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def norm(s: str | None) -> str:
    if not s:
        return ""
    s = s.replace("\\,", " ").replace("\\!", " ")
    s = re.sub(r"\\left|\\right", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("gold_manifest", type=Path)
    ap.add_argument("--unimernet", type=Path)
    ap.add_argument("--paddle", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    manifest = json.loads(args.gold_manifest.read_text(encoding="utf-8"))
    by_id = {x["id"]: x for x in manifest if x.get("gold")}
    sources = {}
    for label, path in (("unimernet", args.unimernet), ("paddle", args.paddle)):
        if path and path.exists():
            sources[label] = {x["id"]: x for x in json.loads(path.read_text(encoding="utf-8"))}

    rows = []
    for item_id, item in by_id.items():
        row = {"id": item_id, "gold": item.get("gold_formula")}
        for provider, data in sources.items():
            obs = data.get(item_id, {}).get("observation", {})
            pred = obs.get("latex")
            row[provider] = {"prediction": pred, "normalized_edit": edit_distance(norm(row["gold"]), norm(pred)) if row["gold"] else None, "status": obs.get("status")}
        rows.append(row)

    payload = {"scope": "human_gold_only", "rows": rows, "note": "Do not use unlabeled agreement as accuracy."}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"gold_cases": len(rows), "providers_available": sorted(sources)}, indent=2))


if __name__ == "__main__":
    main()
