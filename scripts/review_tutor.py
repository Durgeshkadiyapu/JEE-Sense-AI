"""Local operator-only review. No HTTP path can approve a draft."""

import argparse
import hashlib
import json

from app.api.v1.endpoints import arithmetic, hybrid, mock, student, tutor_quality, vision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["list", "show", "approve", "reject"])
    parser.add_argument("rid", nargs="?")
    parser.add_argument("--ticket")
    parser.add_argument("--reviewer")
    parser.add_argument("--candidate", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if not hybrid.DATABASE.exists():
        parser.error("No drafts yet.")
    if args.action == "list":
        with hybrid.store() as db:
            for row in db.execute("SELECT rid,state,reason FROM jobs ORDER BY updated DESC"):
                print(*row)
        return
    if not args.rid:
        parser.error("Provide a record ID.")
    row = mock.approved_question(args.rid)
    with hybrid.store() as db:
        job = db.execute(
            "SELECT * FROM jobs WHERE fingerprint=?", (hybrid.identity(row),)
        ).fetchone()
    if not job:
        parser.error("No current evidence for this question.")
    mock.checked_image(row)
    key = mock.BANK / row["key_image"]
    if hashlib.sha256(key.read_bytes()).hexdigest() != student.verified_layout(row).get("key"):
        parser.error("Printed key image failed verification.")
    if args.action == "show":
        print(
            json.dumps(
                {
                    "question": str(mock.BANK / row["image"]),
                    "key": str(key),
                    "printed": row["printed_answer"],
                    "record_id": args.rid,
                    "paper": row["paper"],
                    "page": row["page"],
                    "state": job["state"],
                    "reason": job["reason"],
                    "digest": job["digest"],
                    "drafts": json.loads(job["drafts"] or "[]"),
                    "quality_flags":[tutor_quality.flags(row,vision.Draft.model_validate(d)) for d in json.loads(job["drafts"] or "[]")],
                    "arithmetic": [
                        arithmetic.inspect_steps(d["steps"])
                        for d in json.loads(job["drafts"] or "[]")
                    ],
                    "ticket": hybrid.ticket(job),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return
    if not args.reviewer or not args.ticket:
        parser.error("Provide the reviewed evidence ticket and reviewer name.")
    hybrid.decide(row, args.ticket, args.reviewer, args.action == "approve", args.candidate)
    print("Decision saved.")


if __name__ == "__main__":
    main()
