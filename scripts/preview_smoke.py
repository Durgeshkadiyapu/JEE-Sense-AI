"""Run via stdin in the network-isolated preview image."""

import gzip
import hashlib
import os
import re
from pathlib import Path

from fastapi.testclient import TestClient

from app import concept_tutor, preview_mentor
from app.api.v1.endpoints import coaching, mock, revision, simulator, student
from app.preview import app

# These checks run on the final runtime filesystem, before demo data is generated.
assert not (revision.PACK or revision.SOLUTION_CHECKS or student.GUIDES or coaching.EXCLUSIONS)
assert not (student.LAYOUTS or coaching.CUES)
assert not any(Path("app").rglob("*.jsonl"))
assert not any(Path("app").rglob("*.pdf"))
assert not any(Path("app").rglob(".env*"))
assert not any(Path("app").rglob("*.sqlite*"))
assert not (Path("app") / "prepwiser_local.py").exists()
assert not (Path("app") / "api/v1/endpoints/chapter_review_327.json").exists()
assert not Path("output").exists()
assert len(concept_tutor.LESSONS) == 92
assert {c["chapterId"] for c in concept_tutor.LESSONS} == {str(n) for n in range(1, 55)}
for card in concept_tutor.LESSONS:
    body = preview_mentor.Turn(question="Explain " + card["topic"])
    item = preview_mentor.guide(body, None)
    assert item.lesson.topic == card["topic"]
    assert item.references.evidence[0].id == item.lesson.evidence_id

simulator.sweep_accounts = lambda: None
with TestClient(app,base_url="https://testserver") as client:
    health = client.get("/healthz").json()
    assert health["commit"] == os.environ["RENDER_GIT_COMMIT"]
    assert health["bank"] == "original-preview" and health["records"] == 525
    assert health["edition"] == "original-525" and health["mocks"] == 5 and health["practice"] == 150
    page = client.get("/learn/")
    assert page.status_code == 200 and "no-store" in page.headers["cache-control"]
    # Test the packaged guide at the URL the homepage iframe actually resolves.
    home = client.get("/learn/assets/home/index.html")
    assert home.status_code == 200
    assert home.text.count('href="jee-sense-ai-guide.pdf"') == 2
    guide = client.get("/learn/assets/home/jee-sense-ai-guide.pdf")
    assert guide.status_code == 200 and guide.headers["content-type"] == "application/pdf"
    assert "attachment" not in guide.headers.get("content-disposition", "").lower()
    assert hashlib.sha256(guide.content).hexdigest() == (
        "b80e16c7ce645ad5dcb4bedec4cb89d4242930c1052c72d587bf8af3de0b8bc6"
    )
    assets = re.findall(r'(?:src|href)="(/learn/assets/[^"]+\.(?:css|js))"', page.text)
    assert any(asset.endswith(".css") for asset in assets)
    assert any(asset.endswith(".js") for asset in assets)
    for asset in assets:
        plain = client.get(asset, headers={"Accept-Encoding": "identity"})
        assert plain.status_code == 200 and "immutable" in plain.headers["cache-control"]
        with client.stream("GET", asset, headers={"Accept-Encoding": "gzip"}) as res:
            assert "accept-encoding" in res.headers["vary"].lower()
            assert res.headers["content-encoding"] == "gzip"
            compressed = b"".join(res.iter_raw())
        assert len(compressed) < len(plain.content)
        assert gzip.decompress(compressed) == plain.content
        cached = client.get(asset, headers={"If-None-Match": plain.headers["etag"]})
        assert cached.status_code == 304 and not cached.content
        assert "accept-encoding" in cached.headers["vary"].lower()
        print(Path(asset).suffix, len(plain.content), "bytes ->", len(compressed), "bytes")
    base = "/api/v1/mock/"
    stats = client.get(base + "overview").json()["historical_importance"]
    assert stats["records"] == 11125 and len(stats["items"]) == 54
    assert sum(row["records"] for row in stats["items"]) == stats["records"]
    library = client.get(base + "library")
    assert "no-store" in library.headers["cache-control"]
    assert library.json()["bank_total"] == 150
    assert client.get(base+"library?level=11").json()["total"] == 84
    assert client.get(base+"library?level=12").json()["total"] == 66
    items = library.json()["items"]
    assert items and all("printed_answer" not in row for row in items)
    assert client.get(base + "library?q=water&mode=bm25").json()["total"] > 0
    rid = items[0]["record_id"]
    assert client.get(base + "library/" + rid + "/image").status_code == 200
    attempt = client.post(base + "library/" + rid + "/practice").json()
    path = base + "attempt/" + attempt["attempt_id"]
    assert client.get(path + "/key/" + rid).status_code == 409
    answer = mock.PREVIEW_ROWS[rid]["printed_answer"]
    assert client.post(path + "/submit", json={rid: answer}).json()["score"] == 4
    assert client.get(path + "/key/" + rid).status_code == 200
    assert client.get("/api/v1/mock/assistant/chats").status_code == 401
    assert client.get(base+"assistant/capabilities").json()["saved_chats"]
    print("Preview OK:", len(concept_tutor.LESSONS), "lessons and 525 original exercises")
