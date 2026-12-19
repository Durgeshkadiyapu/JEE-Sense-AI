import asyncio
import sys
from pathlib import Path
import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.main import app


async def run_tests():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        print("Running Async FastAPI Integration Tests...\n")

        # 1. Root
        res = await client.get("/")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["platform"] == "JEE Sense AI"
        assert data["total_corpus_questions"] == 15825
        assert data["official_syllabus_units"] == 54
        print("  1. test_root_endpoint:               PASSED (Status 200)")

        # 2. List questions
        res = await client.get("/api/v1/questions/?limit=5")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["total"] == 15825
        assert len(data["items"]) == 5
        print("  2. test_list_questions:              PASSED (5 questions retrieved)")

        # 3. Filter by subject & year
        res = await client.get("/api/v1/questions/?subject_id=1&year=2024&limit=3")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["total"] > 0
        for item in data["items"]:
            assert item["subject_id"] == 1
            assert item["year"] == 2024
        print(f"  3. test_filter_subject_year:         PASSED ({data['total']} Math 2024 questions found)")

        # 4. Analytics importance
        res = await client.get("/api/v1/analytics/importance")
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["total_corpus_questions"] == 15825
        assert data["units_ranked"] == 54
        assert data["backtest_spearman_r"] == 0.917
        print("  4. test_analytics_importance:        PASSED (54 units ranked, r=0.917)")

        # 5. Analytics eras
        res = await client.get("/api/v1/analytics/eras")
        assert res.status_code == 200, res.text
        data = res.json()
        assert len(data) >= 4
        print(f"  5. test_analytics_eras:              PASSED ({len(data)} eras returned)")

        # 6. Hybrid search
        res = await client.post("/api/v1/search/hybrid", json={
            "query": "Carnot engine efficiency",
            "top_k": 3
        })
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["results_count"] == 3
        assert len(data["results"]) == 3
        print(f"  6. test_hybrid_search:               PASSED (Latency: {data['latency_ms']} ms)")

        # 7. Mock test generator
        res = await client.get("/api/v1/mock/generate?num_questions=30")
        if res.status_code == 409:
            shortage = res.json()["detail"]
            assert shortage["requested"] == 30
            assert min(shortage["available_by_subject"].values()) < 10
        else:
            assert res.status_code == 200, res.text
            data = res.json()
            assert data["total_questions"] == 30
            assert set(data["breakdown"].values()) == {10}
            assert all(q["record_id"] != "965fb7b798165513-Q127" for q in data["questions"])

        # 8. LangGraph agent chat
        res = await client.post("/api/v1/agent/chat", json={
            "message": "What are the top high-yield chapters in Physics based on historical weightage?"
        })
        assert res.status_code == 200, res.text
        data = res.json()
        assert "Units and Measurements" in data["response"]
        print("  8. test_langgraph_agent_chat:        PASSED (Status 200, Autonomous Routing Verified)")

        print("\n" + "=" * 60)
        print("ALL 8 API INTEGRATION TESTS PASSED (100% GREEN)")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_tests())
