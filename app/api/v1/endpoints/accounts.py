"""Local student identity and opt-in guest transfer."""

from collections import deque
from contextlib import closing
import hashlib
import re
import secrets
import threading
import time

from fastapi import APIRouter, HTTPException, Request, Response
from app.db.student_store import connect, copy_guest

router = APIRouter()
COOKIE = "jee_session"
TTL = 30 * 86400
slots = threading.BoundedSemaphore(2)
lock = threading.Lock()
recent = deque()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(password, salt):
    with slots:
        return hashlib.scrypt(
            password.encode(),
            salt=bytes.fromhex(salt),
            n=2**17,
            r=8,
            p=1,
            maxmem=256 * 1024**2,
        ).hex()


def identity(request):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with connect() as db:
        row = db.execute(
            """SELECT owner,username FROM sessions JOIN accounts USING(owner)
                    WHERE digest=%s AND expires>CURRENT_TIMESTAMP""",
            (digest(token),),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Session expired. Sign in again from Account.")
    return row


def guest_key(request):
    from .mock import GUEST_COOKIE

    value = request.cookies.get(GUEST_COOKIE, "")
    return digest(value) if re.fullmatch("[A-Za-z0-9_-]{43}", value) else None


@router.get("/me")
def me(request: Request, response: Response):
    from . import mock

    response.headers["Cache-Control"] = "private, no-store"
    try:
        user = identity(request)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        return dict(username=None, expired=True, available=0)
    available = 0
    key = guest_key(request)
    documents = 0
    if user and key:
        with closing(mock.attempts()) as db:
            documents = db.execute(
                "SELECT COUNT(*) FROM student_data WHERE owner=?", (key,)
            ).fetchone()[0]
            available = db.execute(
                "SELECT count(*) FROM practice_state WHERE owner=?", (key,)
            ).fetchone()[0]
    return dict(
        username=user[1] if user else None,
        available=available,
        **({"documents": documents} if documents else {}),
    )


def throttle():
    # Local single-server throttle bounds total expensive operations.
    with lock:
        now = time.monotonic()
        while recent and recent[0] < now - 60:
            recent.popleft()
        if len(recent) >= 12:
            raise HTTPException(429, "Too many sign-in attempts. Try again in a minute.")
        recent.append(now)


def identifier(body):
    if "email" in body:
        email = body["email"]
        if (
            "username" in body
            or not isinstance(email, str)
            or len(email) > 254
            or not re.fullmatch(
                r"[A-Za-z0-9_+%-]+(?:[.][A-Za-z0-9_+%-]+)*@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:[.][A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+",
                email,
            )
        ):
            raise HTTPException(422, "Enter one valid email address.")
        return email.lower()
    username = body.get("username")
    if not isinstance(username, str) or not re.fullmatch("[A-Za-z0-9_]{3,32}", username):
        raise HTTPException(422, "Use 3–32 letters (A–Z), digits or underscores.")
    return username.lower()


def password_value(body, key="password"):
    value = body.get(key)
    if not isinstance(value, str) or not 15 <= len(value) <= 128 or not value.strip():
        raise HTTPException(422, "Choose a password of 15–128 characters.")
    return value


@router.post("/register")
@router.post("/login")
def authenticate(request: Request, response: Response, body: dict):
    registering = request.url.path.endswith("/register")
    username = identifier(body)
    password = password_value(body)
    throttle()
    with connect() as db:
        row = db.execute(
            "SELECT owner,password_hash FROM accounts WHERE username=%s", (username,)
        ).fetchone()
    salt, expected = (
        row[1].split(":") if row and not registering else (secrets.token_hex(16), "0" * 128)
    )
    computed = derive(password, salt)
    if not registering and (not secrets.compare_digest(computed, expected) or not row):
        raise HTTPException(401, "Incorrect username or password.")
    token = secrets.token_urlsafe(32)
    with connect() as db:
        if registering:
            owner = "user:" + secrets.token_hex(16)
            if not db.execute(
                """INSERT INTO accounts(owner,username,password_hash) VALUES(%s,%s,%s)
                    ON CONFLICT(username) DO NOTHING RETURNING owner""",
                (owner, username, salt + ":" + computed),
            ).fetchone():
                raise HTTPException(409, "Username unavailable.")
        else:
            owner = row[0]
            if not db.execute(
                "SELECT owner FROM accounts WHERE owner=%s AND password_hash=%s FOR UPDATE", row
            ).fetchone():
                raise HTTPException(401, "Sign in again.")
        db.execute(
            "DELETE FROM sessions WHERE expires<=CURRENT_TIMESTAMP OR digest=%s",
            (digest(request.cookies.get(COOKIE, "")),),
        )
        db.execute(
            "INSERT INTO sessions VALUES(%s,%s,CURRENT_TIMESTAMP+interval '30 days')",
            (digest(token), owner),
        )
    response.set_cookie(
        COOKIE,
        token,
        max_age=TTL,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
    )
    return dict(username=username)


@router.post("/logout")
def logout(request: Request, response: Response, everywhere: bool = False):
    with connect() as db:
        if everywhere:
            user = identity(request)
            if not user:
                raise HTTPException(401, "Sign in first.")
            db.execute("DELETE FROM sessions WHERE owner=%s", (user[0],))
        else:
            db.execute(
                "DELETE FROM sessions WHERE digest=%s",
                (digest(request.cookies.get(COOKIE, "")),),
            )
    response.delete_cookie(COOKIE)
    return dict(signed_out=True)


@router.post("/import")
def transfer(request: Request, response: Response):
    from .mock import GUEST_COOKIE

    user = identity(request)
    if not user:
        raise HTTPException(401, "Sign in first.")
    key = guest_key(request)
    if not key:
        raise HTTPException(409, "No guest history on this browser.")
    with connect() as db:
        count, documents = copy_guest(db, key, user[0], details=True)
    if count or documents:
        response.delete_cookie(GUEST_COOKIE)
    return dict(imported=count, **({"documents_seen": documents} if documents else {}))


def check_current(db, request, body):
    token = request.cookies.get(COOKIE, "")
    throttle()
    row = db.execute(
        """SELECT a.owner,a.password_hash FROM accounts a JOIN sessions s USING(owner)
       WHERE s.digest=%s AND s.expires>CURRENT_TIMESTAMP FOR UPDATE OF a""",
        (digest(token),),
    ).fetchone()
    if not row:
        raise HTTPException(401, "Sign in first.")
    salt, expected = row[1].split(":")
    if not secrets.compare_digest(derive(password_value(body, "current_password"), salt), expected):
        raise HTTPException(401, "Check your current password.")
    return row[0]


def rotate(db, owner, password, response):
    salt = secrets.token_hex(16)
    db.execute(
        "UPDATE accounts SET password_hash=%s WHERE owner=%s",
        (salt + ":" + derive(password, salt), owner),
    )
    db.execute("DELETE FROM sessions WHERE owner=%s", (owner,))
    db.execute("DELETE FROM student_data WHERE owner=%s AND bucket='recovery'", (owner,))
    response.delete_cookie(COOKIE)
    return {"signed_out": True}


@router.put("/password")
def change_password(request: Request, response: Response, body: dict):
    with connect() as db:
        return rotate(
            db, check_current(db, request, body), password_value(body, "new_password"), response
        )


@router.post("/recovery-code")
def recovery_code(request: Request, body: dict):
    """Show the student a single-use offline recovery code once."""
    with connect() as db:
        owner = check_current(db, request, body)
        code = secrets.token_urlsafe(32)
        db.execute(
            """INSERT INTO student_data(owner,bucket,item,payload,version)
        VALUES(%s,'recovery','code',%s,1) ON CONFLICT(owner,bucket,item)
        DO UPDATE SET payload=excluded.payload,updated=CURRENT_TIMESTAMP""",
            (owner, digest(code)),
        )
        return {"code": code}


@router.post("/reset-password")
def reset_password(body: dict, response: Response):
    username = identifier(body)
    password = password_value(body, "new_password")
    throttle()
    code = body.get("code")
    if not isinstance(code, str) or len(code) != 43:
        raise HTTPException(401, "Invalid recovery details.")
    with connect() as db:
        row = db.execute(
            "SELECT owner FROM accounts WHERE username=%s FOR UPDATE", (username,)
        ).fetchone()
        if (
            not row
            or not db.execute(
                """DELETE FROM student_data WHERE owner=%s AND bucket='recovery'
            AND item='code' AND payload=%s RETURNING owner""",
                (row[0], digest(code)),
            ).fetchone()
        ):
            raise HTTPException(401, "Invalid recovery details.")
        return rotate(db, row[0], password, response)
