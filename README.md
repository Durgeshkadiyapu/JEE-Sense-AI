# JEE Sense AI

[Open the student preview](https://jee-sense-preview.onrender.com/learn/)  ·  [Run locally](docs/SETUP.md)  ·  [API guide](docs/STUDENT_PAGE_API.md)  ·  [Engineering docs](docs/README.md)

JEE Sense AI helps students decide what to practise next for **JEE Main**. Start with a topic, take a timed mock, then use the result to plan a revision session.

## Try a study session

1. Open the preview as a guest and choose a subject in Question Explorer.
2. Practise a question, flag it for review and submit. The server scores the attempt and releases the key.
3. Open your results and review mistakes by chapter. For a full mock, set aside **180 minutes for 75 questions**.
4. Sign in to keep progress across sessions. Ask the study assistant to explain inertia, then try the check at the end of the lesson.

## What runs where

| Environment | Exercises and guidance | Storage |
| --- | --- | --- |
| [Public edition in this checkout](docs/ORIGINAL_525.md) | 525 original questions across 54 chapters. The explorer has 150 practice questions and the simulator has five separate 75-question papers. The mentor covers 92 original lessons across all 54 chapters. | Signed-in progress uses PostgreSQL. Guest history is temporary. The hosted revision can differ from the checkout. |
| Private evaluation | 5,358 frozen PrepWiser source records and 35 local study topics. The question images preserve printed notation and diagrams. | Local assets and a separate student store. The private bank is excluded from GitHub. |

Check the running edition at [the hosted health endpoint](https://jee-sense-preview.onrender.com/healthz). This release reports `original-525` and 525 records. The public checkout runs without private PDFs or answer scans. [The preview mentor](docs/PREVIEW_MENTOR.md) matches supported topics to original lessons. When enabled, a signed-in student can opt into a Groq explanation based on the selected topic and original card. The regular lesson works without a provider key.

A source record identifies a question in a particular paper. Similar questions can recur. Printed-key checks establish agreement with the source, and the papers can still contain errors. Topic counts describe the available menu. See [the evaluation notes](docs/ORIGINAL_525.md) for the limits of automated checks.

## How the application fits together

| Layer | Where to look | Responsibility |
| --- | --- | --- |
| Student interface | [frontend](frontend/README.md) | React 19, TypeScript, Tailwind CSS and Vite. Practice, mock exams, study planning, analytics and revision |
| Application | [FastAPI routes](app/api/v1/endpoints/) | Session creation, answer saving, exam deadlines, scoring, recommendations and tutor access |
| Persistence | [Student storage](app/db/student_store.py) | PostgreSQL for accounts and import receipts, SQLite for guest attempts |
| Research | [Extraction](src/sense_ai/) and [tools](scripts/README.md) | PDF reconstruction, source checks and offline evaluation |
| Verification | [Tests](tests/) and [browser checks](frontend/checks/) | Source integrity, account isolation, score calculation, recovery and responsive layouts |

The React app is served at `/learn/` and calls `/api/v1/mock` on the same origin. The server owns scores and deadlines. For deployment, the [preview Dockerfile](app/preview.Dockerfile) limits the shipped files using an [explicit list of build inputs](app/preview.Dockerfile.dockerignore).

## Development

Follow the [setup and testing guide](docs/SETUP.md) for a local preview. The [GitHub workflow](.github/workflows/backend.yml) checks changes on main. Publishing a live release is a separate manual action. Keep environment settings, source files from publishers, student records and browser captures out of commits.

Built by [Kadiyapu Durgesh Kumar](https://github.com/Durgeshkadiyapu) · Computer Science and Engineering, VIT-AP University
