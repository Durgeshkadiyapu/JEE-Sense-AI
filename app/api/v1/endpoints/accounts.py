"""Local student identity and opt-in guest transfer."""

import hashlib
import hmac
import re
import secrets
import threading
from contextlib import closing

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute

from app.db.student_store import connect, copy_guest


class AccountRoute(APIRoute):
    """Keep sensitive inputs out of validation errors, including malformed JSON."""

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def safe(request):
            if request.url.scheme != "https" and request.url.hostname not in {
                "localhost",
                "127.0.0.1",
                "::1",
                "testserver",
            }:
                raise HTTPException(403, "Use HTTPS for account access.")
            if request.method in {"POST", "PUT"}:
                size = request.headers.get("content-length", "")
                if (
                    not size.isascii()
                    or not size.isdecimal()
                    or len(size) > 5
                    or int(size) > 8192
                    or "transfer-encoding" in request.headers
                ):
                    raise HTTPException(413, "Send a sized account request up to 8 KB.")
                if (
                    int(size)
                    and request.headers.get("content-type", "").split(";")[0].strip().lower()
                    != "application/json"
                ):
                    raise HTTPException(415, "Use JSON for account details.")
            try:
                response = await handle(request)
            except RequestValidationError:
                raise HTTPException(422, "Check your account details.") from None
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return safe


router = APIRouter(route_class=AccountRoute)
COOKIE = "jee_session"
TTL = 30 * 86400
slots = threading.BoundedSemaphore(2)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def derive(password, salt):
    if not slots.acquire(timeout=3):
        raise HTTPException(429, "Sign-in busy. Retry shortly.", headers={"Retry-After": "5"})
    try:
        return hashlib.scrypt(
            password.encode(),
            salt=bytes.fromhex(salt),
            n=2**17,
            r=8,
            p=1,
            maxmem=256 * 1024**2,
        ).hex()
    finally:
        slots.release()


def identity(request):
    token = request.cookies.get(COOKIE)
    if token is None:
        return None
    if not re.fullmatch("[A-Za-z0-9_-]{43}", token):
        raise HTTPException(401, "Session expired. Sign in again from Account.")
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
        return {"username": None, "expired": True, "available": 0}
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
    provider = None
    if user and "@" in user[1]:
        with connect() as db:
            provider = db.execute(
                """SELECT (payload::json->>'password_enabled')::boolean FROM student_data
                   WHERE owner=%s AND bucket='google' AND item='provider'""", (user[0],)
            ).fetchone()
    return dict(
        **({"google": True, "password_enabled": provider[0]} if provider else {}),
        username=user[1] if user else None,
        available=available,
        **({"documents": documents} if documents else {}),
    )


def throttle(request, subject, scope):
    """Commit admission independently so failed passwords count across workers."""
    from app.core.config import settings

    address = request.client.host if request.client else "unknown"

    # Trust only the ASGI peer. Never parse forwarded headers from an arbitrary client.
    def bucket(label):
        return hmac.digest(settings.SECRET_KEY.encode(), label.encode(), "sha256").hex()

    keys = [(bucket("address:" + address), 60), (bucket(scope + ":" + subject), 12)]
    wait = 0
    with connect() as db:
        db.execute("""DELETE FROM auth_limits WHERE bucket IN
          (SELECT bucket FROM auth_limits WHERE expires <= CURRENT_TIMESTAMP
           ORDER BY expires LIMIT 100 FOR UPDATE SKIP LOCKED)""")
        for key, cap in keys:
            allowed = db.execute(
                """INSERT INTO auth_limits AS a(bucket, expires, used)
                VALUES(%s,CURRENT_TIMESTAMP + interval '60 seconds',1)
                ON CONFLICT(bucket) DO UPDATE SET
                    used=CASE WHEN a.expires<=CURRENT_TIMESTAMP THEN 1 ELSE a.used+1 END,
                    expires=CASE WHEN a.expires<=CURRENT_TIMESTAMP THEN excluded.expires ELSE a.expires END
                WHERE a.used < %s OR a.expires<=CURRENT_TIMESTAMP
                RETURNING used""",
                (key, cap),
            ).fetchone()
            if not allowed:
                wait = 60
                break
    if wait:
        raise HTTPException(
            429, "Too many attempts. Try again in a minute.", headers={"Retry-After": str(wait)}
        )


def clear_cookie(request, response, name=COOKIE):
    response.delete_cookie(
        name, secure=request.url.scheme == "https", httponly=True, samesite="strict"
    )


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
    if (
        not isinstance(value, str)
        or not 15 <= len(value) <= 128
        or not value.strip()
        or any(0xD800 <= ord(c) <= 0xDFFF for c in value)
    ):
        raise HTTPException(422, "Choose a password of 15–128 characters.")
    return value


@router.post("/register")
@router.post("/login")
def authenticate(request: Request, response: Response, body: dict):
    registering = request.url.path.endswith("/register")
    username = identifier(body)
    password = password_value(body)
    throttle(request, username, "register" if registering else "login")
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
        issue_session(db, request, response, owner, token)
    return {"username": username}


def issue_session(db, request, response, owner, token):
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


@router.post("/logout")
def logout(request: Request, response: Response, everywhere: bool = False):
    with connect() as db:
        if everywhere:
            user = identity(request)
            if not user:
                raise HTTPException(401, "Sign in first.")
            db.execute("SELECT owner FROM accounts WHERE owner=%s FOR UPDATE", (user[0],))
            if not db.execute(
                "SELECT 1 FROM sessions WHERE digest=%s AND owner=%s AND expires>CURRENT_TIMESTAMP FOR UPDATE",
                (digest(request.cookies[COOKIE]), user[0]),
            ).fetchone():
                raise HTTPException(401, "Sign in again.")
            db.execute("DELETE FROM sessions WHERE owner=%s", (user[0],))
        else:
            db.execute(
                "DELETE FROM sessions WHERE digest=%s",
                (digest(request.cookies.get(COOKIE, "")),),
            )
    clear_cookie(request, response)
    return {"signed_out": True}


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
        clear_cookie(request, response, GUEST_COOKIE)
    return dict(imported=count, **({"documents_seen": documents} if documents else {}))


def check_current(db, request, body):
    token = request.cookies.get(COOKIE, "")
    if not re.fullmatch("[A-Za-z0-9_-]{43}", token):
        raise HTTPException(401, "Sign in first.")
    subject = db.execute(
        "SELECT owner FROM sessions WHERE digest=%s AND expires>CURRENT_TIMESTAMP", (digest(token),)
    ).fetchone()
    if not subject:
        raise HTTPException(401, "Sign in first.")
    throttle(request, subject[0], "current")
    db.execute("SELECT owner FROM accounts WHERE owner=%s FOR UPDATE", subject)
    row = db.execute(
        """SELECT a.owner,a.password_hash FROM accounts a JOIN sessions s USING(owner)
       WHERE s.digest=%s AND s.expires>CURRENT_TIMESTAMP FOR UPDATE OF s""",
        (digest(token),),
    ).fetchone()
    if not row:
        raise HTTPException(401, "Sign in first.")
    salt, expected = row[1].split(":")
    if not secrets.compare_digest(derive(password_value(body, "current_password"), salt), expected):
        raise HTTPException(401, "Check your current password.")
    return row[0]


def rotate(db, owner, password, response, request):
    salt = secrets.token_hex(16)
    db.execute(
        "UPDATE accounts SET password_hash=%s WHERE owner=%s",
        (salt + ":" + derive(password, salt), owner),
    )
    db.execute("DELETE FROM sessions WHERE owner=%s", (owner,))
    db.execute("DELETE FROM student_data WHERE owner=%s AND bucket='recovery'", (owner,))
    clear_cookie(request, response)
    return {"signed_out": True}


@router.put("/password")
def change_password(request: Request, response: Response, body: dict):
    with connect() as db:
        return rotate(
            db,
            check_current(db, request, body),
            password_value(body, "new_password"),
            response,
            request,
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
def reset_password(body: dict, response: Response, request: Request):
    username = identifier(body)
    password = password_value(body, "new_password")
    throttle(request, username, "reset")
    code = body.get("code")
    if not isinstance(code, str) or not re.fullmatch("[A-Za-z0-9_-]{43}", code):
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
        return rotate(db, row[0], password, response, request)


# Public OAuth audience. No client secret is needed for a GIS ID token callback.
GOOGLE_CLIENT = "460925856423-csmacrefclphbomdf5eafnoqfk84f34r.apps.googleusercontent.com"
GOOGLE_NONCE = "jee_google_nonce"


@router.get("/google")
def google_config(request: Request, response: Response):
    challenge = secrets.token_urlsafe(32)
    response.set_cookie(
        GOOGLE_NONCE, challenge, max_age=900, httponly=True,
        secure=request.url.scheme == "https", samesite="strict",
    )
    return {"client_id": GOOGLE_CLIENT, "nonce": digest(challenge)}


def verify_google(credential):
    from google.auth import exceptions
    from google.auth.transport.requests import Request as GoogleRequest
    from google.oauth2 import id_token

    try:
        transport = GoogleRequest()
        return id_token.verify_oauth2_token(
            credential, lambda url, **kw: transport(url, timeout=8, **kw), GOOGLE_CLIENT,
        )
    except exceptions.TransportError:
        raise HTTPException(503, "Google verification is unavailable. Please try again.") from None
    except (ValueError, TypeError, KeyError, exceptions.GoogleAuthError):
        raise HTTPException(401, "Google sign-in could not be verified. Try again.") from None


@router.post("/google")
def google_login(request: Request, response: Response, body: dict):
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Open sign-in on this site.")
    challenge = request.cookies.get(GOOGLE_NONCE, "")
    credential = body.get("credential")
    if not re.fullmatch("[A-Za-z0-9_-]{43}", challenge):
        raise HTTPException(401, "Sign-in expired. Reload this page and try again.")
    if not isinstance(credential, str) or not 1 <= len(credential) <= 6500:
        raise HTTPException(422, "Choose a Google account.")
    throttle(request, digest(challenge), "google")
    claims = verify_google(credential)
    subject = claims.get("sub")
    if (claims.get("nonce") != digest(challenge) or claims.get("email_verified") is not True
            or not isinstance(subject, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,255}", subject)):
        raise HTTPException(401, "Google account not verified. Reload and try again.")
    email = identifier({"email": claims.get("email")})
    # A matching email alone never authorizes access to a password account.
    with connect() as db:
        # The existing (owner,bucket,item) key enforces uniqueness in both
        # directions. Write both account-only records in the session transaction.
        key = "google:" + digest(subject)
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (key,))
        linked = db.execute(
            """SELECT a.owner,a.username FROM student_data d
               JOIN accounts a ON a.owner=(d.payload::json->>'owner')
               WHERE d.owner=%s AND d.bucket='google' AND d.item='account'
               FOR UPDATE OF a""", (key,)
        ).fetchone()
        if linked:
            owner, email = linked
        else:
            owner = "user:" + secrets.token_hex(16)
            # A disabled password has no matching scrypt output, even for an empty input.
            created = db.execute(
                """INSERT INTO accounts(owner,username,password_hash) VALUES (%s,%s,%s)
                   ON CONFLICT(username) DO NOTHING RETURNING owner""",
                (owner, email, secrets.token_hex(16) + ":disabled"),
            ).fetchone()
            if not created:
                row = db.execute(
                    "SELECT owner,password_hash FROM accounts WHERE username=%s FOR UPDATE", (email,)
                ).fetchone()
                if not row or db.execute(
                    """SELECT 1 FROM student_data WHERE owner=%s
                       AND bucket='google' AND item='provider'""", (row[0],)
                ).fetchone():
                    raise HTTPException(409, "Use the Google account already linked to this profile.")
                if "current_password" not in body:
                    return {"link_email": email}
                throttle(request, email, "login")
                owner = row[0]
                salt, expected = row[1].split(":")
                if not secrets.compare_digest(derive(password_value(body, "current_password"), salt), expected):
                    raise HTTPException(401, "Check your existing JEE Sense password.")
            db.execute(
                """INSERT INTO student_data(owner,bucket,item,payload,version) VALUES
                   (%s,'google','account',json_build_object('owner',%s::text)::text,1),
                   (%s,'google','provider',json_build_object('password_enabled',%s::boolean)::text,1)""",
                (key, owner, owner, not bool(created)),
            )
            # Only seed an entirely new profile. A subsequent login or link
            # must never overwrite a name the student edited or cleared.
            if created:
                name = claims.get("name")
                if isinstance(name, str) and "@" not in name and 0 < len(name.strip()) <= 64:
                    db.execute(
                        """INSERT INTO student_data(owner,bucket,item,payload,version)
                           VALUES (%s,'profile','me',json_build_object('display_name',%s::text)::text,1)
                           ON CONFLICT DO NOTHING""", (owner, " ".join(name.split()))
                    )
        issue_session(db, request, response, owner, secrets.token_urlsafe(32))
    clear_cookie(request, response, GOOGLE_NONCE)
    return {"username": email}
