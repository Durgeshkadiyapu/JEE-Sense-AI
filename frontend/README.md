# Student web app

React 19 and TypeScript render the student workspace under `/learn/`. Vite builds the client, Tailwind CSS and page styles. The browser calls `/api/v1/mock` on the same origin. The [setup guide](../docs/SETUP.md) covers the Python service, PostgreSQL and a production build.

## Development

Run these commands from `frontend/` with Node 24 and pnpm 11.

| Command | Purpose |
| --- | --- |
| `pnpm install --frozen-lockfile --ignore-scripts` | Install exactly the locked dependencies |
| `pnpm dev` | Open [localhost on port 5173](http://localhost:5173/learn/) with the local FastAPI server on port 8000 |
| `pnpm run build` | Run TypeScript checks and write the deployable app to `dist/` |
| `pnpm dev:render` | Open [localhost on port 5174](http://localhost:5174/learn/) using the hosted preview |
| `pnpm check:render` | Read-only proxy and image checks while the Render development server is running |

Use a test account for Render development. Changes there can persist. The Vite proxy accepts only the matching browser origin and prefixes hosted session cookies with `render_`. Use the same hostname throughout. Keep API keys and database credentials on the server.

## Assets and verification

The locked homepage and its licensed fonts are in [public/assets/home](public/assets/home/). Dashboard styles reuse those font files. Artwork under [src](src/) uses descriptive filenames. Keep the [preview input list](../app/preview.Dockerfile.dockerignore) in sync when adding or renaming assets.

Run `python -B frontend/preview_smoke.py` from the project root with the project environment and Chrome. It runs the [browser checks](checks/) with a temporary local database schema, disposable guest storage and an isolated browser profile. Google sign-in uses a synthetic callback. Live verification requires a registered origin.

The earlier `isolated_smoke.py` harness expects a private catalog. The [student API guide](../docs/STUDENT_PAGE_API.md) covers saving, retries and exam restrictions.

## Performance metrics

The dashboard reads GET /api/v1/mock/performance with days set to 7, 30 or 0 (all time). Periods include the current calendar day in IST. Completion uses the saved result timestamp. Drafts and legacy rows without guest ownership are excluded.

Accuracy divides correct by answered. A skipped question reveals its key on submission, so a later answer is a repeat even if the original attempt was outside the date range. First-try accuracy excludes repeats and immediate guided practice. IDs are compared across completed attempts. Similar questions with different IDs can still appear. A chapter is suggested for review below 60% across at least five first-time answers. This is a transparent practice heuristic, with no claim of validated mastery. Unmatched or changed question versions remain in general totals and are excluded from chapter attribution.

Progress shows up to ten active days or ten timed exam scores. Skips have no accuracy value. Revision results count completed day-one and day-seven skill tasks including skipped checks. Broader chapter tasks and unfinished sessions are excluded. Mistake reasons are optional and assigned to the date of the original session.

