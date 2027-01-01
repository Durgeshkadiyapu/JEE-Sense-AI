# Architecture · JEE Sense AI

[Try the site](https://jee-sense-preview.onrender.com/learn/) · [Release evidence](RELEASE_EVIDENCE.md) · [Setup](SETUP.md) · [API contracts](STUDENT_PAGE_API.md)

A student has twenty minutes and got a Physics question wrong yesterday. What should the next session contain? Three decisions belong to different parts of the system. The scoring service decides what happened, the planner chooses what to practise, and the mentor explains a supported concept. A model response cannot change a mark.

## 1. What runs in the public edition

```mermaid
flowchart TB
  student["Student browser<br/>React + TypeScript + Tailwind CSS"]
  google["Google Identity Services"]
  subgraph render["Render · one Docker web service"]
    web["Built Vite app · /learn/"]
    api["FastAPI · /api/v1/mock"]
    exam["Attempts, deadlines and scoring"]
    plan["Practice search, recommendations and revision"]
    mentor["Study mentor · 92 original lessons"]
    bank["Read-only assets<br/>525 questions, BGE scores and chapter ranks"]
    guest[("Temporary SQLite<br/>Guest attempts")]
  end
  pg[("Supabase PostgreSQL<br/>Accounts and signed-in progress")]
  groq["Groq · optional explanation"]
  web --> student
  student -->|"Same-origin requests"| api
  student <-->|"Optional sign-in"| google
  api --> exam
  api --> plan
  api --> mentor
  bank --> exam
  bank --> plan
  api <-->|"Signed-in state"| pg
  api <-->|"Guest state"| guest
  mentor -.->|"Opt-in topic, lesson and example"| groq
  groq -.->|"Steps checked against supplied evidence"| mentor
```

The [preview entry point](../app/preview.py) serves the browser app and API. [The Docker allowlist](../app/preview.Dockerfile.dockerignore) controls what can enter the build. The [catalogue loader](../app/bank525.py) checks pinned content, image hashes and precomputed scores. The public checkout contains solutions and keys, so this is a practice system. Students should not use it for secure certification.

| Data | Where it lives | What can change it |
| --- | --- | --- |
| Questions, hints, diagrams and worked solutions | Versioned [original assets](../app/original525/) | A reviewed release |
| Guest answers and progress | Temporary server-side SQLite | The guest session. A service restart can discard history |
| Signed-in work | [PostgreSQL student store](../app/db/student_store.py) | Owner-scoped writes. Importing guest work requires confirmation |
| Mentor history | Account storage when explicitly saved | The owner can reopen or delete a saved conversation. Generating an explanation and saving a chat are separate choices |
| Private research corpus | Separate local files and store | Local evaluation workflows. No paper images, answer scans or private textbook passages ship in the public app |

## 2. How an answer becomes revision

```mermaid
sequenceDiagram
  participant S as Student
  participant A as FastAPI
  participant D as Owner state
  participant R as Planner
  S->>A: Choose class, subjects and time
  A->>R: Preview eligible questions
  R-->>S: Return counts and topic reasons
  S->>A: Confirm plan with preview token and request ID
  A->>D: Save attempt and start receipt
  S->>A: Save a draft with its revision
  alt Draft is stale
    A-->>S: Conflict, reload the current draft
  else Accepted
    A->>D: Store answers and the next revision
    A-->>S: Confirm save
  end
  S->>A: Submit attempt
  A->>D: Persist grade and mistake history
  A-->>S: Release score and worked review
  R->>D: Read due mistakes and first attempts
  R-->>S: Suggest a review or an unseen exercise
```

A practice preview and an exam start are different operations. The [practice routes](../app/api/v1/endpoints/student.py) reuse the original start receipt after a lost response. The [simulator](../app/api/v1/endpoints/simulator.py) owns the exam deadline and grades the last accepted draft at expiry. Each correct answer earns 4, each error costs 1 and each blank scores 0. A paper with 50 correct, 13 wrong and 12 blank earns **187/300**.

A wrong answer creates review opportunities on days 0, 1 and 7. The [revision queue](../app/api/v1/endpoints/revision.py) looks for a fresh exercise in the appropriate chapter and class. When inventory runs out it can label a repeat. The [performance view](../app/api/v1/endpoints/performance.py) distinguishes first attempts from retries so that drilling one question cannot silently rewrite the original result.

## 3. Three retrieval decisions

| Student action | Implementation | Fallback or limitation |
| --- | --- | --- |
| Search for “time of flight” | [Explorer ranking](../app/bank525.py) combines a BM25 lexical ranking with precomputed BGE term similarities and concept tags over 150 practice exercises. | Filters narrow the candidates. An unsupported query can return no results. The five mock papers stay out of search. |
| Ask what to practise next | [Recommendations](../app/api/v1/endpoints/recommendations.py) use recent first attempts, class eligibility, chapter rank and a separate table of directed question similarities. | A class or subject with little history starts with a broader plan. The system can shorten a chapter session when it cannot fill it. |
| Ask for a concept explanation | [Mentor](../app/preview_mentor.py) resolves a supported concept to an original card. [Lesson search](../app/card_search.py) can suggest choices using BM25, vocabulary and spelling. | A typo alone cannot trigger generation. When the provider is unavailable or evidence checks fail, the card remains readable. |

**Why separate the indexes?** A student searching by a topic needs a match between words and questions. A student revisiting an error needs a different question about the same idea. The first index has 1,957 vocabulary entries. The second has 4,788 directed same-chapter scores. Offline computation keeps both lookups available without running an embedding model on every request.

**How much weight does exam history get?** For each subject and year, divide the chapter count by the subject total. Weight the mean yearly share by 75% and the most recent share by 25%. Rank chapters within each subject. The historical adjustment adds at most 0.03 to recommendation priority. Recent performance uses up to 12 first encounters, a six-answer half-life and smoothing toward 50% for small samples. See [the ranking evaluation](ORIGINAL_525.md#historical-replay-and-limitations).

**What leaves the service?** With generation enabled and explicitly selected, a supported concept supplies a predefined topic, original lesson and example to Groq. The request excludes the raw student message, profile, answers and history. Generated steps must cite supplied evidence and stay labelled as unverified. Study planning and marking run in the application. See [mentor behavior](PREVIEW_MENTOR.md).

## 4. Read or run the code

| Start here | Follow the request |
| --- | --- |
| [Browser routes](../frontend/src/main.tsx) | [API client](../frontend/src/api.ts) → [account handler](../app/api/v1/endpoints/accounts.py) → [storage](../app/db/student_store.py) |
| [Practice and mock tests](../tests/test_original525.py) | [Question catalogue](../app/bank525.py) → [practice](../app/api/v1/endpoints/mock.py) → [exam](../app/api/v1/endpoints/simulator.py) |
| [Student journey test](../frontend/checks/original-525.mjs) | [Dashboard](../frontend/src/dashboard/Dashboard.tsx) → [mentor UI](../frontend/src/Coach.tsx) → [mentor contract](PREVIEW_MENTOR.md) |
| [Release workflow](../.github/workflows/backend.yml) | [Docker build](../app/preview.Dockerfile) → [health](https://jee-sense-preview.onrender.com/healthz) → [readiness](https://jee-sense-preview.onrender.com/readyz) |

Follow [local setup](SETUP.md) for a disposable development database. The API and the 525-question bank run without the private research collection or a Groq account.
