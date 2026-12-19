"""Bind the local search vectors to a verified ML snapshot and duplicate families."""
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.api.v1.endpoints import mock
from app.api.v1.endpoints.library_search import signature, stem


def rebuild(snapshot_dir):
    manifest = json.loads((snapshot_dir / "manifest.json").read_text("utf8"))
    source = snapshot_dir / "snapshot.csv"
    if hashlib.sha256(source.read_bytes()).hexdigest() != manifest["files"]["snapshot.csv"]:
        raise ValueError("Snapshot checksum mismatch")
    pool = mock.catalog()
    records = {}
    with source.open(encoding="utf8") as stream:
        for row in csv.DictReader(stream):
            k = row["record_id"]
            if (k in records or not row["family"] or k not in pool
                    or any(row[f] != pool[k][f] for f in ("pixel_sha256", "paper_sha256", "subject"))):
                raise ValueError(f"Invalid snapshot row {k}")
            cid = 0 if "key_watch" in row["reason"] else int(row["chapter_id"])
            records[k] = [row["pixel_sha256"], row["family"], cid]
    if not pool or records.keys() != pool.keys():
        raise ValueError("Refresh the ML snapshot for the approved bank")
    folder = mock.BANK / "search"
    path = mock.BANK.parent / "records.jsonl"
    text = mock.keyword_index(path, path.stat().st_mtime_ns)
    ids = sorted(pool)
    sig = signature(ids, [stem(text.get(k, pool[k].get("stem_text", ""))) for k in ids])
    with np.load(folder / "search.npz", allow_pickle=False) as data:
        if str(data["signature"]) != sig or data["E"].shape != (len(pool), 384):
            raise ValueError("Rebuild the local search index first")
    temp = folder / "cohorts.pending"
    temp.write_text(json.dumps(dict(signature=sig, records=records), separators=(",", ":")), "utf8")
    temp.replace(folder / "cohorts.json")
    print("Bound", len(records), "records")


if __name__ == "__main__":
    rebuild(Path(sys.argv[1]))

