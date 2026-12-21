"""Isolated PostgreSQL checks for account security and recovery."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import psycopg
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from student_fixture import temporary_schema

from app.api.v1.endpoints import accounts, mock
from app.db import student_store as store

db_test = pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES") != "1", reason="local PostgreSQL")


def client(host="https://school.example"):
    app = FastAPI()
    app.include_router(mock.router)
    return TestClient(app, base_url=host)


def test_input_handling():
    with client() as c:
        marker = "fictional-private-field"
        invalid = c.post("/account/login", json=[marker])
        assert invalid.status_code == 422 and marker not in invalid.text
        assert c.post("/account/login", json={"password": "X" * 8300}).status_code == 413
        assert c.post("/account/login", content="bad").status_code == 415
        c.cookies.set(accounts.COOKIE, "broken")
        assert c.get("/account/me").json()["expired"]
        assert c.get("/attempts").status_code == 401
    with client("http://school.example") as c:
        assert c.get("/account/me").status_code == 403


def test_origin_boundary():
    from app.main import app

    c = TestClient(app, base_url="https://school.example")
    path = "/api/v1/mock/account/login"
    for h in [{"origin": "https://different.example"}, {"sec-fetch-site": "cross-site"}]:
        assert c.post(path, json={}, headers=h).status_code == 403
    assert c.post(path, json={}, headers={"origin": "https://school.example"}).status_code == 422
    c.close()


@db_test
def test_admission_shared_concurrent():
    def attempt(i):
        request = SimpleNamespace(client=SimpleNamespace(host=f"192.0.2.{i}"))
        try:
            accounts.throttle(request, "private@example.org", "login")
            return 200
        except HTTPException as exc:
            assert exc.headers["Retry-After"] == "60"
            return exc.status_code

    with temporary_schema():
        with ThreadPoolExecutor(max_workers=5) as pool:
            status = list(pool.map(attempt, range(15)))
        assert status.count(200) == 12 and status.count(429) == 3
        accounts.throttle(SimpleNamespace(client=None), "other", "login")
        with store.connect() as db:
            keys = db.execute("SELECT bucket FROM auth_limits").fetchall()
            assert all(len(k) == 64 and "@" not in k for (k,) in keys)
            db.execute("UPDATE auth_limits SET expires=now()-interval '1 minute'")
        assert attempt(1) == 200


@db_test
def test_reset_race_and_persisted_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(mock, "guest_database", lambda: tmp_path / "guest.sqlite")
    login = {"username": "Example_Student", "password": secrets.token_hex(16)}
    with temporary_schema(), client() as a, client() as b:
        response = a.post("/account/register", json=login)
        assert response.status_code == 200
        assert "secure" in response.headers["set-cookie"].lower()
        assert "no-store" in response.headers["cache-control"]
        old = a.cookies[accounts.COOKIE]
        assert (
            a.put("/profile", json={"display_name": "Persisted", "version": 0}).status_code == 200
        )
        assert b.post("/account/login", json=login).status_code == 200
        assert b.cookies[accounts.COOKIE] != old

        def issue():
            return a.post(
                "/account/recovery-code", json={"current_password": login["password"]}
            ).json()["code"]

        first = issue()
        code = issue()
        new = secrets.token_hex(16)
        change = {"username": login["username"], "code": code, "new_password": new}
        assert b.post("/account/reset-password", json={**change, "code": first}).status_code == 401
        with store.connect() as db:
            assert db.execute(
                "SELECT payload FROM student_data WHERE bucket='recovery'"
            ).fetchone() == (accounts.digest(code),)
        with ThreadPoolExecutor(2) as workers:
            statuses = list(
                workers.map(
                    lambda c: c.post("/account/reset-password", json=change).status_code, [a, b]
                )
            )
        assert sorted(statuses) == [200, 401]
        with store.connect() as db:
            assert db.execute("SELECT count(*) FROM sessions").fetchone() == (0,)
            assert db.execute(
                "SELECT count(*) FROM student_data WHERE bucket='recovery'"
            ).fetchone() == (0,)
        with client() as fresh:
            fresh.cookies.set(accounts.COOKIE, old)
            assert fresh.get("/profile").status_code == 401
            fresh.cookies.clear()
            assert fresh.post("/account/login", json=login).status_code == 401
            assert fresh.post("/account/login", json={**login, "password": new}).status_code == 200
            assert fresh.get("/profile").json()["display_name"] == "Persisted"
            assert fresh.post("/account/logout").status_code == 200
            assert (
                fresh.post("/account/register", json={**login, "username": "Different"}).status_code
                == 200
            )
            assert fresh.get("/profile").json().get("display_name") != "Persisted"


@db_test
def test_migration_rollback_and_drift():
    with temporary_schema():
        with store.connect() as db:
            db.execute("DROP TABLE auth_limits")
            db.execute("DROP INDEX sessions_owner")
            db.execute(
                "INSERT INTO accounts(owner,username,password_hash) VALUES('test','student','disabled')"
            )
        with store.connect() as db:
            assert store.migrate(db)
            db.rollback()
            assert db.execute("SELECT to_regclass('auth_limits')").fetchone() == (None,)
            assert store.migrate(db)
            assert not store.migrate(db)
            assert db.execute("SELECT username FROM accounts").fetchone() == ("student",)
        with pytest.raises(psycopg.errors.UndefinedColumn), store.connect() as db:
            db.execute("ALTER TABLE auth_limits RENAME COLUMN used TO wrong_name")
            store.migrate(db)
        with store.connect() as db:
            assert not store.migrate(db)
