"""Opt in with JEE_TEST_POSTGRES=1 on a local development database."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor
import pytest
from student_fixture import temporary_schema
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.v1.endpoints import mock, accounts, simulator
from app.db import student_store as store

pytestmark = pytest.mark.skipif(
    os.getenv("JEE_TEST_POSTGRES") != "1", reason="requires local PostgreSQL"
)


@pytest.fixture
def clients(tmp_path, monkeypatch):
    from test_simulator import bank

    pool = bank()
    monkeypatch.setattr(mock, "BANK", tmp_path)
    monkeypatch.setattr(mock, "catalog", lambda: pool)
    monkeypatch.setattr(mock, "checked_image", lambda row: None)
    monkeypatch.setattr(mock, "reviewed_chapters", lambda p: ({}, dict.fromkeys(p, 1)))
    app = FastAPI()
    app.include_router(mock.router)
    with temporary_schema(), TestClient(app) as a, TestClient(app) as b:
        yield a, b, dict(username="Student_1", password=secrets.token_hex(16))


def test_sessions(clients):
    a, b, login = clients
    assert (
        a.post(
            "/account/register", json=dict(username="abc", password="abc")
        ).status_code
        == 422
    )
    created = a.post("/account/register", json=login)
    assert created.json() == dict(username="student_1")
    assert (
        "HttpOnly" in created.headers["set-cookie"]
        and "samesite=strict" in created.headers["set-cookie"].lower()
    )
    token = a.cookies[accounts.COOKIE]
    with store.connect() as db:
        assert db.execute("SELECT digest FROM sessions").fetchone() == (
            accounts.digest(token),
        )
        assert (
            login["password"]
            not in db.execute("SELECT password_hash FROM accounts").fetchone()[0]
        )
    assert b.post("/account/register", json=login).status_code == 409
    assert (
        b.post(
            "/account/login", json={**login, "password": secrets.token_hex()}
        ).status_code
        == 401
    )
    assert b.post("/account/login", json=login).status_code == 200
    assert a.post("/account/logout?everywhere=true").status_code == 200
    assert b.get("/attempts").status_code == 401
    assert b.get("/account/me").json()["expired"]
    assert b.post("/account/login", json=login).status_code == 200
    with store.connect() as db:
        db.execute("UPDATE sessions SET expires=now()")
    assert b.post("/exams").status_code == 401


def test_transfer_and_scoring(clients):
    a, b, login = clients
    b.post("/exams")
    path = "/attempt/" + a.post("/attempts?num_questions=1").json()["attempt_id"]
    rid = a.get(path).json()["questions"][0]["record_id"]
    assert a.post(path + "/submit", json={rid: "1"}).json()["score"] == -1
    draft = a.post("/exams").json()["attempt_id"]
    assert a.get(path).status_code == 409
    cookie = a.cookies[mock.GUEST_COOKIE]
    assert a.post("/account/register", json=login).status_code == 200
    assert a.get("/attempts").json()["items"] == []
    assert a.get("/account/me").json()["available"] == 2
    assert a.post("/account/import").json() == {"imported": 2}
    assert mock.GUEST_COOKIE not in a.cookies
    assert len(a.get("/revision").json()) == 3
    assert a.get("/performance?days=0").json()["completed"] == 1
    assert a.get("/performance").json()["completed"] == 1
    assert (
        b.post("/account/register", json={**login, "username": "another"}).status_code
        == 200
    )
    assert b.get(path).status_code == 404
    assert b.post(path + "/submit").status_code == 404
    b.cookies.clear()
    b.cookies.set(mock.GUEST_COOKIE, cookie)
    assert b.post("/account/login", json=login).status_code == 200
    assert b.post("/account/import").status_code == 409
    assert b.get("/attempt/" + draft).json()["exam"]
    assert len(b.get("/attempts").json()["items"]) == 2
    assert b.post(path + "/submit").status_code == 409
    assert b.post("/attempt/" + draft + "/submit").json()["score"] == 0
    new = "/attempt/" + b.post("/attempts?num_questions=1").json()["attempt_id"]
    q = a.get(new).json()["questions"][0]["record_id"]
    assert a.put(new + "/answers?revision=0", json={q: "1"}).status_code == 200
    assert b.put(new + "/answers?revision=0", json={q: "2"}).status_code == 409
    with ThreadPoolExecutor(2) as workers:
        scores = list(
            workers.map(
                lambda c: c.post(new + "/submit?revision=1").json()["score"], [a, b]
            )
        )
    assert scores == [-1, -1]
    assert len(b.get("/revision").json()) == 6


def test_expiry(clients, monkeypatch):
    a, b, login = clients
    a.post("/account/register", json=login)
    exam = a.post("/exams").json()["attempt_id"]
    data = a.get("/attempt/" + exam).json()
    rid = data["questions"][0]["record_id"]
    assert (
        a.put(
            "/exams/" + exam,
            json=dict(
                revision=0, answers={rid: "2"}, flagged=[], visited=[0], position=0
            ),
        ).status_code
        == 200
    )
    monkeypatch.setattr(simulator, "now", lambda: data["exam"]["deadline"] + 1)
    simulator.sweep_accounts()
    simulator.sweep_accounts()
    assert a.get("/attempt/" + exam).json()["result"]["score"] == 4
    assert a.get("/performance").json()["completed"] == 1


def test_import_rollback_and_retry(clients):
    a, b, login = clients
    token = a.post("/attempts?num_questions=1").json()["attempt_id"]
    guest = accounts.digest(a.cookies[mock.GUEST_COOKIE])
    a.post("/account/register", json=login)
    with pytest.raises(RuntimeError, match="interrupt"):
        with store.connect() as conn:
            owner = conn.execute("SELECT owner FROM accounts").fetchone()[0]
            assert store.copy_guest(conn, guest, owner) == 1
            raise RuntimeError("interrupt before commit")
    with store.connect() as conn:
        assert conn.execute("SELECT count(*) FROM guest_imports").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM attempts").fetchone() == (0,)
    assert a.get("/account/me").json()["available"] == 1
    assert a.post("/account/import").json() == {"imported": 1}
    assert a.get("/attempts").json()["items"][0]["attempt_id"] == token
    assert a.post("/account/logout").status_code == 200
    assert a.get("/attempt/" + token).status_code == 404


def test_overlapping_exam_import_is_atomic(clients):
    a, _, login = clients
    guest = a.post("/exams").json()["attempt_id"]
    assert a.post("/account/register", json=login).status_code == 200
    account = a.post("/exams").json()["attempt_id"]
    assert account != guest
    assert a.post("/account/import").status_code == 409
    assert a.get("/attempt/" + guest).status_code == 404
    assert a.post("/exams").json()["attempt_id"] == account
    assert a.post("/attempt/" + account + "/submit").status_code == 200
    assert a.post("/account/import").json() == {"imported": 1}
    assert a.post("/exams").json()["attempt_id"] == guest
    assert a.get("/attempt/" + account).status_code == 409
