# Release evidence · 1 January 2027

[Public app](https://jee-sense-preview.onrender.com/learn/) · [Checked revision](https://github.com/Durgeshkadiyapu/JEE-Sense-AI/commit/e44f47268c43d7e71be31cd41f25ee7a89ccb21e) · [CI run](https://github.com/Durgeshkadiyapu/JEE-Sense-AI/actions/runs/53131110023) · [Architecture](ARCHITECTURE.md)

This is a dated record of the Original 525 deployment. Compare the revision at [health](https://jee-sense-preview.onrender.com/healthz) before attributing these checks to a newer build.

## A two-minute product tour

1. Open [Question Explorer](https://jee-sense-preview.onrender.com/learn/#library) as a guest. Search for **Projectile motion**. Select the exercise about delayed braking and try a hint.
2. Give an answer and end the practice session. Review the worked solution. For an incorrect answer, check [Mistakes](https://jee-sense-preview.onrender.com/learn/#mistakes) and [Revision](https://jee-sense-preview.onrender.com/learn/#revision).
3. For persistent progress, [sign in](https://jee-sense-preview.onrender.com/learn/#account) and open the [study mentor](https://jee-sense-preview.onrender.com/learn/#coach). Try **Explain coordination number**. The card works with generation off. Preview the linked chapter practice.
4. To sign out, choose the profile in the sidebar or the mobile avatar, then **Account → Manage → Sign out**. The [account link](https://jee-sense-preview.onrender.com/learn/#account) opens the controls directly.

## What the deployed checks established

| Check | Observed behavior |
| --- | --- |
| Inventory | 525 original questions with worked solutions. Each subject has 50 regular practice exercises and 125 exam questions. The collection includes 105 figures. |
| Browser journeys | Isolated Chrome sessions at 1366 and 390 pixels exercised search, no-result recovery, personalised practice, hints, flags, answer saving, reloads, scoring, mistakes, revision and mock review. These were browser viewports. |
| Account persistence | One synthetic account registered and chose Class 11 Physics for 20 minutes. A fresh mobile login after redeployment restored the profile, wrong answer, note, sketch, bookmark and day 0, 1 and 7 reviews. Access to its attempt after logout returned 404. |
| Recommendations | An error led to a different same-chapter exercise. A correct retry scored +4 and changed the due count from one to zero. A stale notebook write was rejected. |
| Google login | The initial release showed a button while Google rejected its iframe with HTTP 400. [The fix](../frontend/src/GoogleSignIn.tsx) exposes only the site origin while the button is mounted. Both tested widths received 200. Local tests exercised a synthetic callback. Personal sign-in was outside automation. |
| Mentor | Three opt-in Groq examples returned steps in 3.28 to 4.91 seconds. All nine quotes matched the supplied lesson or example. The results were 3 seconds, 6 donor atoms and 24 students. Physics changed the notation for initial vertical speed without defining it. |
| QA | The local backend run passed 119 tests and skipped one requiring the private bank. Eight isolated Chrome suites passed with disposable PostgreSQL. TypeScript, Vite and GitHub CI passed. One lazy-loaded JS chunk exceeded Vite's 500 kB warning threshold. |

The five-paper run and guest journeys took place on `4c1270f`. The two-file Google fix changed the sign-in component and its regression check. On `e44f472`, the release smoke test rechecked the database, frontend assets, inventory, a practice diagram hash, worked solution, scoring and mock rotation. Signed-in persistence and the three live mentor examples were verified on this later build.

### Five exam submissions

The test supplied answer patterns from the published manifest. Each row tests grading, with all 75 questions accounted for. All 375 question IDs were distinct across the five papers. Rotation returned to paper 1.

| Paper | Correct | Incorrect | Blank | Expected | Observed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 75 | 0 | 0 | 300 | 300 |
| 2 | 50 | 13 | 12 | 187 | 187 |
| 3 | 56 | 19 | 0 | 205 | 205 |
| 4 | 60 | 8 | 7 | 232 | 232 |
| 5 | 62 | 13 | 0 | 235 | 235 |

These scores check the marking logic against the stored keys. A separate [30-question content spot check](ORIGINAL_525_CHECKS.md) covered a sample. Independent review of the full bank remains open.

## Search, ranking and chapter classification

### Explorer regression on the public bank

Run this from the repository root with the [development environment](SETUP.md). This command needs neither a database nor a provider key.

```sh
python -m scripts.evaluate_original_search
```

| Correct chapter at rank 1 | BM25 | Semantic | Hybrid |
| --- | ---: | ---: | ---: |
| Chapter names | 52/54 | 54/54 | 54/54 |
| Student-style queries | 31/36 | 36/36 | 36/36 |

The [queries](../scripts/evaluate_original_search.py) influenced development. The result is a regression check. Semantic and hybrid tied here. Neither row establishes general search accuracy or ranks the quality of explanations.

### Historical ranking

The chapter ranking table aggregates **11,125 mapped metadata entries** from 2020 to 2026. The history overlaps the local bank. Adding these counts would overstate the inventory. With 2020 to 2025 as inputs, the internal 2026 replay had Spearman rank correlation **0.852** and mean absolute error **0.820 percentage points** across 54 chapters. Chemistry had the lowest rank correlation at 0.681. The [method and scope](ORIGINAL_525.md#historical-replay-and-limitations) describe both the experiment and the later release table.

### Separate local ML experiment

The local research bank contains **5,358 source records**. AI-assisted source review checked the question images and their printed keys. The internal review process kept 888 additional records on hold. Repeated or similar questions can exist across papers. Published keys can contain errors.

The experiment predicted a chapter given the subject. Training through 2024 used 3,702 records. Model selection used 637 records from 2025, followed by a fit on all 4,339. The same 618 eligible 2026 records were scored for the earlier and selected classifiers. Short text and detected overlap with older material were excluded. The 2026 set had been studied before.

| Original subject supplied | Cases | Earlier correct | Selected correct | Selected accuracy |
| --- | ---: | ---: | ---: | ---: |
| Mathematics | 131 | 110 | 119 | 90.84% |
| Physics | 236 | 200 | 200 | 84.75% |
| Chemistry | 251 | 175 | 192 | 76.49% |
| Overall | 618 | 485 | 511 | 82.69% |

The nonlinear kernel ridge classifiers used different feature sets. Mathematics used word, character and mathematical features. Chemistry combined TF-IDF and BGE features from the question and options. Physics retained stem-only features. Macro F1 rose from **0.760 to 0.811**. The paired predictions contained 31 corrections and five regressions. An additional group of 34 short-text cases produced only 21 matches and remained outside the primary evaluation.

These figures measure agreement with mapped chapter labels from one source. They cannot establish generalisation to other publishers, solution accuracy or student learning gains. The raw records and predictions remain local. The public bank already has chapter labels. Its recommendations use aggregate history and precomputed question similarities.

## Reproduction limits

Use [the setup commands](SETUP.md) for local tests, [the grading and rotation tests](../tests/test_original525.py) for the five mock papers, and [the browser journey](../frontend/checks/original-525.mjs) for desktop and mobile checks. Credentials and private source materials are excluded from this repository. The deploy record is a point-in-time smoke test, with no load, uptime or physical-device guarantees.
