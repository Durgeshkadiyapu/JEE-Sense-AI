"""Exercise the real account handlers in a disposable PostgreSQL schema."""
import os
import secrets

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from google.oauth2 import id_token

from student_fixture import temporary_schema
from app.api.v1.endpoints import accounts
from app.db import student_store as store

origin = "https://school.example"
email = "student@example.org"


@pytest.fixture
def flow(monkeypatch):
    if os.getenv("JEE_TEST_POSTGRES") != "1":
        pytest.skip("local PostgreSQL")
    app = FastAPI()
    app.include_router(accounts.router)
    with temporary_schema(), TestClient(app, base_url=origin, headers={"origin": origin}) as client:
        config = client.get("/google").json()
        claims = dict(email=email, email_verified=True, sub="009123", nonce=config["nonce"])

        def verify(token, transport, audience):
            assert audience == config["client_id"] == accounts.GOOGLE_CLIENT
            if token != "approved":
                raise ValueError("invalid credential")
            return claims

        monkeypatch.setattr(id_token, "verify_oauth2_token", verify)
        yield client, claims


def test_create_rejoin_and_replay(flow):
    c, claims = flow
    data = {"credential": "approved"}
    result = c.post("/google", json=data)
    assert result.json() == {"username": email}
    assert "HttpOnly" in result.headers["set-cookie"]
    assert c.get("/me").json()["password_enabled"] is False
    assert c.post("/google", json=data).status_code == 401
    assert c.post("/logout").is_success
    claims.update(email="new@example.org", nonce=c.get("/google").json()["nonce"])
    assert c.post("/google", json=data).json() == {"username": email}
    with store.connect() as db:
        assert db.execute("SELECT count(*) FROM accounts").fetchone() == (1,)
    assert c.post("/login", json={"email": email, "password": "a different password"}).status_code == 401


def test_link_preserves_owner_and_password(flow):
    c, claims = flow
    password = secrets.token_urlsafe(24)
    login = {"email": email, "password": password}
    assert c.post("/register", json=login).is_success
    with store.connect() as db:
        original = db.execute("SELECT owner FROM accounts").fetchone()
    assert c.post("/logout").is_success
    data = {"credential": "approved"}
    assert c.post("/google", json=data).json() == {"link_email": email}
    assert c.post("/google", json=dict(data, current_password="not the right password")).status_code == 401
    assert not c.get("/me").json()["username"]
    assert c.post("/google", json=dict(data, current_password=password)).is_success
    assert c.get("/me").json()["password_enabled"]
    with store.connect() as db:
        assert db.execute("SELECT owner FROM student_data WHERE bucket='google' AND item='provider'").fetchone() == original
    assert c.post("/logout").is_success
    assert c.post("/login", json=login).is_success
    claims.update(sub="other", nonce=c.get("/google").json()["nonce"])
    assert c.post("/google", json=data).status_code == 409


def test_reject_unverified_or_wrong_browser(flow):
    c, claims = flow
    data = {"credential": "approved"}
    assert c.post("/google", json=data, headers={"origin": "https://other.example"}).status_code == 403
    assert c.post("/google", json={"credential": "invalid"}).status_code == 401
    claims["email_verified"] = False
    assert c.post("/google", json=data).status_code == 401
    claims.update(email_verified=True, nonce="different")
    assert c.post("/google", json=data).status_code == 401
    assert not c.get("/me").json()["username"]


def test_mapping_and_session_roll_back_together(flow, monkeypatch):
    c, _ = flow
    def fail(*args):
        raise RuntimeError("session unavailable")
    monkeypatch.setattr(accounts, "issue_session", fail)
    with pytest.raises(RuntimeError, match="session unavailable"):
        c.post("/google", json={"credential":"approved"})
    with store.connect() as db:
        assert db.execute("SELECT count(*) FROM student_data WHERE bucket='google'").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM accounts").fetchone() == (0,)


def test_google_name_seeds_only_new_profile(flow):
    c, claims = flow
    claims["name"] = "  Meera   Rao "
    assert c.post("/google", json={"credential": "approved"}).is_success
    with store.connect() as db:
        assert db.execute(
            "SELECT payload::json->>'display_name' FROM student_data WHERE bucket='profile'"
        ).fetchone() == ("Meera Rao",)
        db.execute("""UPDATE student_data SET payload='{"display_name":"Chosen name"}'
                      WHERE bucket='profile'""")
    assert c.post("/logout").is_success
    claims.update(name="Google name", nonce=c.get("/google").json()["nonce"])
    assert c.post("/google", json={"credential": "approved"}).is_success
    with store.connect() as db:
        assert db.execute(
            "SELECT payload::json->>'display_name' FROM student_data WHERE bucket='profile'"
        ).fetchone() == ("Chosen name",)


@pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES") != "1", reason="local PostgreSQL")
def test_local_signed_credentials_through_google_library(monkeypatch):
    """Exercise the installed verifier. Only its certificate transport is local."""
    import json
    import time
    from types import SimpleNamespace
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from google.auth import crypt, exceptions, jwt
    from google.auth.transport.requests import Request

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signer = crypt.RSASigner(key, key_id="test-only")
    pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    unavailable = False

    def certificates(self, url, **kwargs):
        assert kwargs["timeout"] == 8
        if unavailable:
            raise exceptions.TransportError("offline")
        return SimpleNamespace(status=200, data=json.dumps({"test-only": pem}).encode())

    monkeypatch.setattr(Request, "__call__", certificates)
    app = FastAPI()
    app.include_router(accounts.router)
    with temporary_schema(), TestClient(app, base_url=origin, headers={"origin": origin}) as client:
        challenge = client.get("/google")
        assert "httponly" in challenge.headers["set-cookie"].lower()
        assert "secure" in challenge.headers["set-cookie"].lower()
        config = challenge.json()
        now = int(time.time())
        claims = dict(email=email, email_verified=True, sub="synthetic123", nonce=config["nonce"],
                      aud=config["client_id"], iat=now - 30, exp=now + 300,
                      iss="https://accounts.google.com")

        def login(**changes):
            token = jwt.encode(signer, {**claims, **changes}).decode()
            response = client.post("/google", json={"credential": token})
            assert token not in response.text
            return response

        unavailable = True
        assert login().status_code == 503
        unavailable = False
        for changes in (dict(aud="other-app"), dict(iss="https://issuer.example"),
                        dict(exp=now - 10), dict(nonce="old-browser"), dict(email_verified=False)):
            assert login(**changes).status_code == 401
            assert not client.get("/me").json()["username"]
        assert login().json() == {"username": email}
        assert client.get("/me").json()["google"] is True
        assert login().status_code == 401
        assert client.post("/logout").is_success
        assert not client.get("/me").json()["username"]
