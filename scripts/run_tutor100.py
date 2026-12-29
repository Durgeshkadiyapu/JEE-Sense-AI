"""Run from the repository root with python -B -m scripts.run_tutor100. Never touches the student cache."""

import hashlib
import json
import os
import time
from pathlib import Path

from app.api.v1.endpoints import hybrid, mock, student, vision
from app.api.v1.endpoints import vision_runner as vr
from scripts.tutor_bench import MANIFEST, OUT, freeze

SHA = "c78c8aeac6bc23829cf41d323965e45294451309382afca0fc6f39e634664876"


def save(path, obj):
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), "utf8")
    os.replace(tmp, path)


def main():
    assert hashlib.sha256(MANIFEST.read_bytes()).hexdigest() == SHA
    sample = freeze()
    pool = mock.catalog()
    dest = OUT / "v3"
    dest.mkdir(exist_ok=True)
    version = hashlib.sha256(Path(vr.__file__).read_bytes()).hexdigest()
    meta = dest / "config.json"
    if meta.exists():
        assert json.loads(meta.read_text())["runner"] == version
    else:
        save(
            meta,
            {"runner": version, "manifest": SHA, "model": vr.MODEL_SHA, "projector": vr.PROJ_SHA},
        )

    def run(runner, row, raw, i, path):
        passes = []
        for second in (False, True):
            t = time.perf_counter()
            draft, stop, usage = vr.infer(runner, raw, row["type"], second)
            passes.append(
                {
                    "seconds": round(time.perf_counter() - t, 3),
                    "stop": stop,
                    "usage": usage,
                    "draft": draft.model_dump() if draft else None,
                }
            )
            save(path.with_suffix(".progress"), passes)
        drafts = [vision.Draft.model_validate(p["draft"]) for p in passes if p["draft"]]
        key = row["printed_answer"]
        for p in passes:
            p["match"] = bool(
                p["draft"]
                and p["draft"]["readable"]
                and hybrid.equivalent(row["type"], p["draft"]["answer"], key)
            )
        verdict = hybrid.assess(row, drafts) if len(drafts) == 2 else "invalid_output"
        result = {
            "index": i,
            "record_id": row["record_id"],
            "key": key,
            "passes": passes,
            "state": verdict or "pending_review",
            "runner": version,
        }
        save(path, result)
        print(
            i,
            row["record_id"],
            [p["stop"] for p in passes],
            [p["match"] for p in passes],
            result["state"],
            sum(p["seconds"] for p in passes),
            flush=True,
        )

    t = time.perf_counter()
    with vr.Runner() as runner:
        print("warmup_seconds", time.perf_counter() - t, flush=True)
        for i, item in enumerate(sample, 1):
            path = dest / f"{i:03}.json"
            if path.exists():
                continue
            row = pool[item["record_id"]]
            raw = mock.checked_image(row)
            assert (
                hashlib.sha256((mock.BANK / row["key_image"]).read_bytes()).hexdigest()
                == student.verified_layout(row)["key"]
            )
            run(runner, row, raw, i, path)
            if i == 3 and not any(
                p["draft"]
                for j in range(1, 4)
                for p in json.loads((dest / f"{j:03}.json").read_text("utf8"))["passes"]
            ):
                raise RuntimeError("No valid output from first six passes")


if __name__ == "__main__":
    main()
