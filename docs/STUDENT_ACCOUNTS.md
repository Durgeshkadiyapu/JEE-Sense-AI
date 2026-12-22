# Student accounts · local setup and recovery

Use the project virtual environment, a local PostgreSQL database configured through the existing application settings and a role permitted to create a schema. Keep credentials outside version control. Run from the project root in PowerShell.

```powershell
.venv/Scripts/python.exe -B -m app.db.student_store
Set-Location frontend
pnpm run build
Set-Location ..
.venv/Scripts/python.exe -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [Student account](http://127.0.0.1:8000/learn/#account). Create a username and a unique password, then save the password securely. The API accepts case-insensitive usernames or email identifiers. Email addresses are unverified and no recovery email is sent. A signed-in student can generate a single-use offline recovery code with their current password. Both password changes and password resets invalidate existing sessions and codes. See the [student page contracts](STUDENT_PAGE_API.md) for the new endpoints. Use the same hostname when returning to guest work. Cookies for localhost and 127.0.0.1 are separate.

## Storage and ownership

The versioned PostgreSQL schema `jee_student_v1` stores accounts, hashed session tokens, attempt snapshots, answers, mistakes, revision links, timed exams, import receipts, profiles, paper notes, bookmarks, annotations, mistake reflections and recovery code digests. The initializer takes a transaction lock and checks the expected tables on repeat runs. It does not upgrade the public research schema. Approved question images still come from the local bank. Keep that bank with any server backup.

Guests use the original SQLite store. To transfer progress, finish saving in all tabs, sign in on the browser that holds the guest cookie, then choose **Import guest history** and confirm. Only import your own sessions. All attempts belonging to that guest are copied together, including active deadlines and saved answers. Guest documents transfer with the attempts, including when only documents exist. Existing account documents take precedence where keys match. Unowned legacy attempts stay unclaimed. The transfer receipt prevents a second claim. A successful response removes the old guest cookie. The original SQLite rows remain on disk, so protect the database and browser cookies. Signing out without importing leaves browser guest work visible to the next user of that profile.

## Recovery

Before upgrades, stop the server and back up PostgreSQL, the SQLite database and bank files together. Restrict backup access. The schema initializer uses transactional DDL. A failed creation rolls back automatically. An interrupted transfer before commit leaves SQLite intact and can be retried. If the connection fails after commit, check account history before retrying. A repeat import returns a conflict.

For an application rollback, stop the server, preserve both stores, restore the previous guest application and frontend build, then restart on loopback. Keep the student schema for forward recovery. Account-only attempts require the account-enabled build. Guest mode cannot recover an old guest cookie after import. Never attach old rows by guessing ownership.

## Verification

Run against a development database only. Tests use a new random test schema and remove it at the end. Browser checks require local Chrome and a built frontend.

```powershell
$env:JEE_TEST_POSTGRES="1"
.venv/Scripts/python.exe -B -m pytest -q tests/test_accounts.py tests/test_practice_snapshot.py tests/test_revision.py tests/test_simulator.py tests/test_performance.py
.venv/Scripts/python.exe -B frontend/isolated_smoke.py
.venv/Scripts/python.exe -B frontend/isolated_smoke.py --accounts
```

## Security scope

Use loopback only. The API uses same-origin requests, HttpOnly strict cookies, HTTPS-only secure flags on HTTPS, 30-day expiry and server-side revocation. Passwords use salted scrypt with N = 131072, r = 8 and p = 1 following [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Two simultaneous hashes may consume about 256 MiB. The local throttle allows 12 authentication attempts per process per minute across all users. Before public use, review HTTPS, shared throttling, recovery, monitoring, backup restoration and permissions under Step 11.

## Sign in with Google

No new schema privileges are needed. A reserved google bucket in PostgreSQL student_data maps a digest of the Google subject to the student owner. The reverse record marks whether password sign-in is enabled. The two records and session are committed together, and guest transfers exclude this bucket. Existing password accounts with the same email require their current password to link. Username-only accounts continue to use password sign-in. Google-only students manage recovery with Google. Guest transfer remains opt-in.

Use the Google Identity Services JavaScript popup on the web client configured in accounts.py. Register each exact origin in Google Cloud, including https://jee-sense-preview.onrender.com and http://localhost:5173 for local Vite. Add http://localhost:5174 only if using dev:render. The ID token is verified server-side. No client secret or redirect URI is used. Never log credentials. For a manual check, sign in with a permitted test account, finish onboarding, sign out, then sign in again and verify that the same profile opens.
