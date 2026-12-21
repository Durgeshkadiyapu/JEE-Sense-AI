# JEE Sense AI frontend handoff

Start with [setup and browser checks](README.md) and the [integration notes](../docs/FRONTEND_INTEGRATION.md). The current React source takes precedence over older prototypes and status reports.

## Design decisions

Keep the approved homepage, rocket login, interactive study cards, Dashboard V2.1, Question Explorer V1, Practice V1 and the book-and-star submission animation. Keep experimental scrolling and button effects out. Work one page at a time and preserve the API calls, accessibility and mobile interactions.

Study Assistant opens at /learn/#assistant. See src/Mentor.tsx, src/senseLayout.css, src/senseLesson.tsx and src/Assistant.tsx. The projectile animation belongs to an unscored worked example. Practice opens the actual question scan and its available guidance. Keep example content separate from student history. Check the scratchpad, notes and return to practice.

## Local dependencies

Run pnpm install --frozen-lockfile --ignore-scripts and pnpm run build inside frontend. Use the FastAPI setup in README.md for integration testing. Verify both desktop and phone layouts. The public checkout omits exam papers, extracted corpus fixtures, approved scans and keys, student databases, private settings and local model outputs. A build alone cannot verify live questions or scoring. Do not substitute demo results for missing data.

Docker Compose needs POSTGRES_PASSWORD in a private local .env or shell. For existing databases use the existing database password. The standalone database inspection scripts read POSTGRES_PASSWORD from the shell. The stratified audit and ingestion verification scripts read DATABASE_URL from the shell. Never commit local environment files.
