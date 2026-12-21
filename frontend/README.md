# JEE Sense student web app

This React and TypeScript client uses the existing FastAPI practice endpoints under /api/v1/mock. Choose the original exercises on Render or your full local question bank. No PDFs, keys, credentials or attempt records belong in the frontend build.

## Render development

Use Node 24 and pnpm 11. From the project root run the following in PowerShell.

    Set-Location frontend
    pnpm install --frozen-lockfile --ignore-scripts
    pnpm dev:render

Open http://localhost:5174/learn/ in Chrome or Edge. Keep the localhost hostname for the Secure cookies. To check the live bank, question image and origin guard, run `pnpm check:render` from frontend in another terminal while Vite is running. This check reads data only. Allow time for Render to wake up.

The browser uses relative /api/v1/mock/ routes. Vite validates the originating page before translating Host and Origin for the fixed HTTPS backend. Only the two JEE cookies are exchanged with Render. Their development names have a render_ prefix to separate them from the local sessions. Use a test account since the preview persists progress. No API keys, database credentials or CORS changes are needed.

The preview identifies itself with X-JEE-Bank. Its exercise years label sets. Older profile responses omit avatar, city, motto and weekly study days. Those preferences stay in the current tab on those servers. Onboarding estimates the split locally for this older contract, then saves via PUT profile. Servers with extended profiles continue to use the plan preview endpoint, Mint, Class 10 and server-backed pass fields. The hosted model generation endpoint is disabled by the preview backend.

## Local run

Use Node 24 and pnpm 11. From the project root in PowerShell, run the following.

    Set-Location frontend
    pnpm install --frozen-lockfile --ignore-scripts
    pnpm run build
    Set-Location ..
    .\.venv\Scripts\python.exe -m uvicorn app.main:app

Open http://127.0.0.1:8000/learn/ and use one browser profile for all attempts. The HTML root redirects here when the build is present at server startup. The classic library remains at /classic. API clients requesting JSON from / keep the existing behavior. Restart the server after the first build. For development, start FastAPI first and use pnpm dev from frontend. The Vite proxy forwards /api to the local backend.

## Isolated browser check

With Chrome installed and the local approved bank present, run the following from the project root after building.

    .\.venv\Scripts\python.exe -B frontend\isolated_smoke.py

The harness serves the real catalog on loopback. It redirects mock SQLite connections to a temporary directory, disables the background deadline sweep in the test process and uses a disposable browser profile. It exercises actual application routes and does not need account credentials. The API tests exercise the deadline sweep separately.

## Scope

The UI includes library filters, zoom, single practice, untimed sessions, the timed simulator, history, review and revision. Guest access depends on the same browser cookie. Only acknowledged saves survive disconnection and reload. The approved images have generic labels, since reliable mathematical transcripts and diagram descriptions are still incomplete. Worked solutions appear only for the curated subset. The Performance page summarizes completed attempts in this guest profile. Use /learn/#dashboard for direct access.

## Performance metrics

The dashboard reads GET /api/v1/mock/performance with days set to 7, 30 or 0 (all time). Periods include the current calendar day in IST. Completion uses the saved result timestamp. Drafts and legacy rows without guest ownership are excluded.

Accuracy divides correct by answered. A skipped question reveals its key on submission, so a later answer is a repeat even if the original attempt was outside the date range. First-try accuracy excludes repeats and immediate guided practice. IDs are compared across completed attempts. Similar questions with different IDs can still appear. A chapter is suggested for review below 60% across at least five first-time answers. This is a transparent practice heuristic, with no claim of validated mastery. Unmatched or changed question versions remain in general totals and are excluded from chapter attribution.

Progress shows up to ten active days or ten timed exam scores. Skips have no accuracy value. Revision results count completed day-one and day-seven skill tasks including skipped checks. Broader chapter tasks and unfinished sessions are excluded. Mistake reasons are optional and assigned to the date of the original session.

