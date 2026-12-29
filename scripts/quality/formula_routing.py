from __future__ import annotations

import argparse
import json
from pathlib import Path

from sense_ai.domain.math.targeted_router import build_targeted_routes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("regression", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    rows = []
    for qfile in sorted(args.regression.glob("*/questions.json")):
        data = json.loads(qfile.read_text(encoding="utf-8"))
        for q in data.get("questions", []):
            routes = build_targeted_routes(q.get("formula_regions", []))
            rows.append(
                {
                    "paper": qfile.parent.name,
                    "question_number": q.get("question_number"),
                    "route_count": len(routes),
                    "routes": [r.to_dict() for r in routes],
                }
            )
    payload = {
        "questions": len(rows),
        "questions_routed": sum(r["route_count"] > 0 for r in rows),
        "routes": sum(r["route_count"] for r in rows),
        "rows": rows,
        "provider_status": {
            "unimernet_importable": False,
            "reason": "Provider is intentionally isolated and is not installed in the frozen core environment; no model inference was performed.",
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps({k: payload[k] for k in ["questions", "questions_routed", "routes"]}, indent=2)
    )


if __name__ == "__main__":
    main()
