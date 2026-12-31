# Run and verify JEE Sense AI

Use the original exercise preview for development without a paper collection. The commands below use PowerShell from the repository root, Python 3.13, uv, Node 24, pnpm 11 and PostgreSQL 16. Use a dedicated local database whose role can create schemas. Keep the hosted database separate.

## 1. Install dependencies

For a **new checkout**, install the locked Python dependencies and the browser client. Use a fresh virtual environment for this step. On an existing setup, keep the environment that supplies any additional private research dependencies.

```powershell
uv sync --locked --extra dev --no-install-project --python 3.13
uv pip install --python .venv/Scripts/python.exe "google-auth[requests]==2.63.7"
Push-Location frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
Pop-Location
```

The Google token verifier is installed separately to match the preview container. The browser tests use a synthetic sign-in callback. They never require a personal Google account.

## 2. Set up the local database

Set `DATABASE_URL` and `SECRET_KEY` in the process environment or an untracked `.env` at the project root. Use a URL of the form `postgresql+asyncpg://USER:PASSWORD@127.0.0.1:5432/DATABASE` with your own local values. Generate a private random secret and keep it stable between runs. No hosted keys are needed.

```powershell
.\.venv\Scripts\python.exe -B -m app.db.student_store
.\.venv\Scripts\python.exe -B -m uvicorn app.preview:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [the app](http://127.0.0.1:8000/learn/). The [525-question edition](ORIGINAL_525.md) is the default. Leave `JEE_ORIGINAL_525` unset or set it to `1`. [Health](http://127.0.0.1:8000/healthz) identifies the exercise bank. [Readiness](http://127.0.0.1:8000/readyz) checks built files and student storage. If readiness fails, check the database settings, initialize the schema and restart the server after building the client. The [account guide](STUDENT_ACCOUNTS.md) covers guest imports and recovery.

## 3. Run focused checks

Use the local development database only. The account tests create and remove temporary schemas. The preview rehearsal checks its own restricted file set with outbound network access disabled.

```powershell
$env:JEE_TEST_POSTGRES = "1"
$env:JEE_TEST_BANK = "0"
$env:JEE_LIVE_GROQ = "0"
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_http_safety.py tests/test_preview.py tests/test_original525.py tests/test_accounts.py tests/test_account_hardening.py tests/test_simulator.py tests/test_preview_mentor.py tests/database/test_connection.py tests/test_google_login.py
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_annotation_review.py tests/test_question_boundaries.py tests/test_option_math.py tests/test_boundary_math_fragments.py tests/test_adversarial_mutation_suite.py tests/test_verified_gate.py tests/test_geometry_sanity.py tests/test_reconstruction.py tests/test_formula_detection.py
.\.venv\Scripts\python.exe -B scripts/check_preview_inputs.py frontend/dist
```

With Chrome installed, run the browser checks in a separate process. Each run opens an ephemeral local server, uses disposable storage and removes its captures. Supply a check name for a shorter run.

```powershell
.\.venv\Scripts\python.exe -B frontend/preview_smoke.py workspace original-525
.\.venv\Scripts\python.exe -B frontend/preview_smoke.py
```

The broader research suite includes cases that need private source papers, trained artifacts or a separate research database. The focused checks above cover the application and source reconstruction without those inputs.
