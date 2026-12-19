from fastapi.testclient import TestClient

from app.api.v1.endpoints import revision
from test_revision import room, start


def test_post_submit_only(room, monkeypatch):
    c, _, pool = room
    row = pool["5"]
    row.update(question_number=7, paper="sample")
    check = dict(record_id="5", status="ai_checked", computed="2", answer="2", number=7,
                 paper="sample", type=row["type"], paper_sha256=row["paper_sha256"],
                 pixel_sha256=row["pixel_sha256"], solution="Private working")
    monkeypatch.setattr(revision, "SOLUTION_CHECKS", {"5":check})
    assert revision.pack_item(row) is None
    path = start(c, "5")
    assert "Private working" not in c.get(path).text
    assert c.get(path+"/review").status_code == 409
    c.post(path+"/submit",json={"5":"1"}).raise_for_status()
    review = path+"/review"
    assert c.get(review).json()["items"]["5"]["explanation"] == "Private working"
    with TestClient(c.app) as other:
        assert other.get(review).status_code == 404
    for field in ("status","computed","answer","number","paper","type","record_id",
                  "pixel_sha256","paper_sha256"):
        with monkeypatch.context() as patch:
            patch.setitem(check, field, "hold")
            assert c.get(review).json()["items"]["5"]["explanation"] is None
    row["printed_answer"] = "1"
    assert "5" not in c.get(review).json()["items"]


def test_ledger():
    for rid, check in revision.SOLUTION_CHECKS.items():
        assert check["record_id"] == rid
        assert check["status"] in {"hold","ai_checked"}
        if check["status"] == "ai_checked":
            assert check["computed"] == check["answer"]
            assert check["solution"].strip()
        else:
            assert not check["solution"] and check["note"]
