# JEE Sense AI · Original 525

The public build uses original practice material, a real FastAPI application and a PostgreSQL account store. Check `GET /healthz` on any running instance before quoting a live count. This edition reports `edition=original-525`, `records=525`, `practice=150` and `mocks=5`. The separate 5,358-record research bank and its private source materials stay outside the build.

## Walk through a student's session

1. Register a disposable test account. Select Class 11, Physics and 20 minutes. The profile preview asks the server to allocate eight questions. Confirm the plan and start from the dashboard.
2. Open a hint, answer a question, flag it, save and reload. The stored answers and navigation state should return. A second tab cannot silently overwrite a newer draft.
3. Submit. Open the worked steps, annotate a mistake and inspect the revision queue. Compare recent accuracy with first-attempt accuracy on Performance.
4. Ask the mentor to explain inertia. Inspect the original concept card, example and checkpoint. Save a concept chat only if desired. Reopen it from the same account or delete it.
5. Start a mock. Reload to check the running clock and saved answers. Submit to unlock results, then retry an incorrect item. Sign out and sign back in to verify that the result persists and the next mock has advanced.

## Inventory and study scope

| Inventory | Physics | Chemistry | Mathematics | Total |
| --- | ---: | ---: | ---: | ---: |
| Class 11 practice | 28 | 29 | 27 | 84 |
| Class 12 practice | 22 | 21 | 23 | 66 |
| Five mock papers | 125 | 125 | 125 | 375 |
| Total | 175 | 175 | 175 | 525 |

- The explorer starts with 150 exercises covering 54 project chapters. Each chapter has two to five practice questions. Students can deliberately browse beyond their plan. Automatic mixed plans apply the selected subjects and class. Drop-year and general plans use both classes.
- Each paper contains 20 single-answer and five integer questions in each subject. Students have 180 minutes for 300 marks. There are 420 single-answer questions, 105 integer questions and 105 questions with figures across the entire collection. The figure count overlaps the other categories.
- Each original has two hints, a worked explanation and a key. Image and content hashes protect the binding between them. The API supplies the current prompt, choices and diagram. The UI renders the real choices and preserves the enlarged image for reference.
- Each student receives the five fixed papers in rotation. After five papers, the application labels retakes. Opening a second test while one is active resumes the existing attempt. Finished questions are eligible for owner-specific retries. Their inclusion in the code repository makes these practice tests unsuitable for secure, high-stakes assessment.
- The public app has a separate archive for matching receipts from the previous 90-question release. Access depends on the owner's attempts or saved papers and matching hashes. Archive rows do not increase the 525 count or enter new practice searches.

## System boundaries

```mermaid
flowchart LR
    Browser[React student app] --> API[FastAPI]
    API --> Profile[Account and study preferences]
    API --> Plan[Plan, recommendations and revision]
    API --> Attempts[Attempts, time limits and marking]
    Profile --> PG[(PostgreSQL)]
    Attempts --> PG
    Attempts --> Temp[(Temporary SQLite for guests)]
    Plan --> History[Owner history and chapter evidence]
    History --> PG
    History --> Temp
    Plan --> Bank[Original prompts, figures and BGE scores]
    Attempts --> Bank
    API --> Mentor[Study mentor]
    Mentor --> Cards[Original concept cards]
    Cards -. Opt-in card text only .-> Groq[Groq]
```

| Implementation | What to examine |
| --- | --- |
| [App entry](../app/preview.py) and [loader](../app/bank525.py) | Build the public catalogue from pinned assets. The ready check validates the built frontend and database schema. |
| [Student endpoints](../app/api/v1/endpoints/student.py) | Save preferences, preview the session, validate a preview token and reuse a receipt after a lost response. |
| [Practice](../app/api/v1/endpoints/mock.py) and [exam simulator](../app/api/v1/endpoints/simulator.py) | Check ownership, version draft writes and grade the stored responses on the server. Correct answers earn 4, incorrect answers lose 1, and blanks score 0. At expiry the latest accepted draft determines the result. |
| [Recommendations](../app/api/v1/endpoints/recommendations.py) | Weight recent first encounters, shrink small samples toward 50%, apply a bounded chapter-importance adjustment and choose a same-chapter match using precomputed BGE cosine scores. The chapter adjustment is capped at 0.03. |
| [Revision](../app/api/v1/endpoints/revision.py) and [analytics](../app/api/v1/endpoints/performance.py) | Schedule checks on days 0, 1 and 7. Prefer fresh same-class, same-chapter material. When it runs out, label a retry of the original error. Distinguish first attempts, guided checks and repeats. |
| [Mentor](../app/preview_mentor.py) | Match a supported concept to one of 92 original lessons. Provide owner-specific study planning and feedback. Keep saving and optional generation separate. See the [privacy and API contract](PREVIEW_MENTOR.md). |

The recommendation system uses 4,788 directed, same-chapter question similarities. It excludes future mock items and already seen practice suggestions. The dashboard can fill remaining slots with labelled repeats, subject to inventory. A student who asks for a single chapter may receive a shorter session.

## Step 1 · Practice coverage and search

This is the local 525 release candidate. Hosted inventory is a separate check. The 150 regular practice questions still span the same 54 chapter groups. Twenty-seven groups have only two questions. Some subtopics remain absent.

- Three existing practice slots now have new content and versioned IDs. P127 combines projectile flight time and braking, C05 uses a limiting reagent to determine carbonate purity, and M102 connects logarithms with arithmetic and geometric progressions. The last replaces a recurrence exercise. The archived source is unchanged. The new questions have two hints each and updated solutions. These local draft changes are separate from the older hosted 90-question receipt archive.
- The revision changes ten other topic headings for accuracy. The before-and-after comparison verified all 375 mock records unchanged and 522 untouched question images. The new renderings were inspected. Independent subject review of the bank is still outstanding.
- [Practice topic tags](../scripts/practice_topics.txt) supply names for concepts that may be absent from the stem. [The export](../scripts/build_original_search.py) includes the practice prompts, headings and tags. It excludes worked steps, keys, student data and all mock questions. The CPU export precomputes BGE-small-en-v1.5 term similarities for 1,957 vocabulary entries. Question-to-question similarities for recommendations remain separate.
- In Explorer, a search for “time of flight” leads to the projectile problem. Try “limiting reagent”, “AP and GP”, or “class 11 physics projectile motion”. Use “Brownian motion” to check an unsupported search. Class, subject, bookmark, figure and type filters constrain the results.
- Hybrid and semantic modes both use topic matching and minimum query coverage. This prevents a generic term such as “motion” from surfacing unrelated problems. They can still miss unfamiliar paraphrases. Hybrid also uses BM25. The BM25-only and exact modes remain available. A known topic outside the selected filters can correctly return no results.

### Search evaluation

Run `python -m scripts.evaluate_original_search` for the [development cases](../scripts/original_search_cases.py). A chapter hit means the first question belongs to the intended chapter. An exercise hit means the first question has an accepted exercise ID. An empty result passes only for a prompt marked unavailable. Compare only like tasks within a row.

| Internal check | First run | Current regression |
| --- | ---: | ---: |
| Chapter title, correct chapter first | 54/54 | 54/54 |
| Student-style wording, correct chapter first | 31/36 | 36/36 |
| Specific practice topics, correct item first | 21/36 | 36/36 |
| Corresponding unavailable topics, empty results | 7/18 | 18/18 |
| Follow-up set, correct item first | 16/27 | 27/27 |
| Later set, correct item first | 23/27 | 27/27 |
| Last internal set, correct item first | 23/27 | 27/27 |
| Unavailable prompts in those three sets, empty results | 27/27 | 27/27 |

The first two query sets used the earlier bank as a baseline. The later prompts were introduced at successive points during development. The last check missed four descriptions involving string frequency, capillary tubes, p subshells and continuity at the origin. All four returned empty results. Topic descriptions were expanded after seeing these misses. All 150 exercise titles now retrieve their own record first. These regression totals indicate that known cases are covered. They cannot estimate general search quality, answer accuracy or learning gains. A separate evaluation with independently written queries would be needed for those search claims.

## Step 3 · Chapter importance and personalised practice

The 525 edition uses [54 chapter summaries](../app/original525/importance.json) derived from 11,125 mapped historical entries spanning 2020–2026. Of 11,593 entries in the PrepWiser metadata study, 468 could not be mapped. Most assignments rely on source tags. The 5,358-record research bank overlaps this sample. These counts describe evidence for ranking, separate from the 525 playable questions. Only aggregate chapter totals, shares, ranks and syllabus labels ship with the app. The previous edition retains its own 4,393-record snapshot.

1. For each year, divide a chapter's count by that year's total for its subject. This keeps years with more papers from dominating. Combine 75% of the mean annual share with 25% of the last year's share. Give equal scores the same rank. Ranks changed for 42 of the 54 chapters relative to the previous snapshot.
2. Start with the student's class and subject preferences. Give the largest group of startable due reviews priority. An already reserved retry stays visible in Revision and cannot start twice. A student can still explicitly choose another chapter.
3. A mistake in either of the last two fresh answers qualifies a chapter for an unseen suggestion. Weight up to 12 first encounters with a half-life of six answers and smooth small samples towards 50%. Add at most 0.03 to the priority score based on within-subject rank. For instance, rank 6 of 20 contributes 0.03 × 14/19, about 0.022. This never changes marks. The closest eligible unseen question comes from the offline BGE similarity table.
4. For mixed plans, use due retries and personalised picks first. Spread remaining places across chosen subjects and chapters with fewer encounters. Historical rank breaks ties. Exhaust fresh practice before filling with labelled repeats. Reserve mock items for exams and owner-specific review of completed mistakes.
5. Inspect the plan before starting. Mixed previews explain the rule. Chapter previews and personal suggestions report the historical rank and period. For a new Class 12 Physics profile, Optics leads the initial topic list. The default session still covers several chapters.

The [offline exporter](../scripts/export_original_importance.py) reads the frozen aggregate count table and the public syllabus. To reproduce it locally, run `python -m scripts.export_original_importance PATH_TO_SOURCE_COUNTS_JSON --output CHECK.json` with the original count file and compare the resulting digest to `IMPORTANCE_SHA` in [the loader](../app/bank525.py). No raw papers or student records are inputs. Startup checks the digest, chapter names, subjects, totals, within-subject sums and ranks.

### Historical replay and limitations

The historical replay estimates the 2026 distribution using only the six preceding years. The 2026 sample contains 1,408 mapped entries. The production candidate then recalculates the shares through 2026. The full-period estimates, 2026 estimates and observed 2026 shares for all 54 chapters matched the earlier study to its four-decimal precision in percentage points.

| Evaluation scope | Spearman rank correlation | Mean absolute error in percentage points |
| --- | ---: | ---: |
| Overall, 54 chapters | 0.852 | 0.820 |
| Physics | 0.866 | 0.737 |
| Chemistry | 0.681 | 0.767 |
| Mathematics | 0.822 | 1.014 |

This is a historical replay on previously studied data. The results cannot establish official exam weightage, future paper coverage or gains in student marks. The public edition already has chapter labels, so automated classification of private PDF crops stays in the research workflow.

## Step 4 · Study mentor

The public mentor now covers all 54 project chapters with 92 original lessons, up from 35 lessons in 22 chapters. Physics and Chemistry have 31 each. Mathematics has 30. Thirty chapters currently have just one lesson. This measures breadth at chapter level. The library does not cover every subtopic or solve arbitrary numerical questions.

### What a student can do

- Sign in, open Study mentor and enter “Why is time of flight twice the time of ascent?” The lesson explains the equal-height assumption, works through an example and checks whether the argument still holds for a lower landing point. The answer stays collapsed until requested.
- Search **Browse 92 topics** by lesson, alternative name or chapter and select a subject. For example, search for “coordination” in Chemistry. A topic button opens the original lesson in one click. Preview chapter practice to see availability, time and review counts. Only **Start session** creates an attempt. A chapter exercise can test a different subtopic.
- From the feedback on a submitted mistake, select **Review chapter concepts**. The catalogue opens filtered to that chapter. The explicit chapter choice can cross the usual class preference. Clear the chapter filter to browse everything.
- A loose phrase or spelling error can offer up to three related topics. Select a title to confirm the intended lesson. Selecting a title resets external generation. Only an explicit opt-in on a supported question can send an original title, lesson and example to Groq. The optional generated explanation remains labelled unverified.

### Implementation and evaluation

[Original lessons](../app/concept_lessons.py) and [additional lessons](../app/lesson_extensions.py) supply explanations, worked examples and self-checks. The [direct matcher](../app/concept_tutor.py) recognises whole aliases and narrowly defined question forms. The [suggestion ranker](../app/card_search.py) applies BM25 with emphasis on titles, aliases and concept vocabulary. It corrects longer unfamiliar words conservatively for suggestions only. The public app does not load a neural model for this search. The [API](PREVIEW_MENTOR.md) binds each explanation to a source ID and keeps study guidance and scoring on the server.

Run `python -m scripts.evaluate_mentor` for the local [development prompts](../scripts/mentor_probes.py). A first-place hit counts either a correct direct lesson or a correct first suggestion. It measures routing, not solution correctness. The tests also exercise the actual request handler.

| Internal evaluation | Initial observation | Current regression |
| --- | --- | --- |
| One request per chapter | 10/54 first with the original library, 53/54 with expanded cards and the previous BM25 | 54/54 first |
| Conversational and typo requests | 24/30 first with the expanded library and previous BM25 | 30/30 first |
| Unrelated requests | 11/12 empty with the expanded library and previous BM25 | 12/12 empty |
| Later internal spot check | 15/18 first, 16/18 in the first three | 18/18 first after vocabulary changes |

An offline CPU comparison with BGE-small-en-v1.5 ranked the intended chapter first in 52/54 cases and the intended topic first in 26/30 conversational cases. It embedded the question and each lesson's title, aliases, explanation and example. Some unrelated queries had higher cosine similarity than supported ones. The small local ranker fit the hosting budget and kept ambiguous requests behind a student choice.

Across the final 102 on-topic prompts the server returned nine direct lessons and 93 lists of choices. All 12 unrelated prompts received no lesson or suggestion. The later set exposed weaknesses with closed circuits, onto functions and integration bounds. Those cases shaped the final vocabulary. These are internal development checks. A new independent set would be needed to estimate generalisation. A separate warm run of the Python routing handler took about 0.43 ms at the median and 1.42 ms at the 95th percentile over 342 calls. This excludes authentication, network, storage, page rendering and Groq.

## Step 5 · Upgrade and release checks

The local upgrade rehearsal passed. The [release report](ORIGINAL_525_CHECKS.md) covers the account migration, a chapter attribution fix, provider checks, privacy, browser recovery and the 30-question content review. Live Google sign-in, the hosted database and the deployed 525 edition still need verification.

Use `python -m scripts.select_original_audit` to reproduce the sample metadata and check the image hashes. The script omits solutions and keys. All 30 blind answers matched. The sample covers 30 chapters, 12 figures, both classes and all five mocks. Treat it as an AI spot check of those 30 originals.

## Reproduce and verify

Follow [setup](SETUP.md) for the local database, frontend and isolated browser checks. The checked-in runtime files are enough to run the public app. Optional asset regeneration needs the frozen original authoring folder and the pinned local encoder. Never substitute another bank.

```powershell
python -m scripts.revise_original_practice ORIGINAL_DIST NEW_EXPORT
node scripts/render_525.cjs NEW_EXPORT RENDERS
python -m scripts.package_525 NEW_EXPORT RENDERS BGE_FOLDER
python -m scripts.build_original_search BGE_FOLDER
python -m scripts.evaluate_original_search
```

On a deliberate content change, verify the source digests, review generated images and check the new manifest and search digests before updating the loader pins. The app fails closed on mismatches. Keep credentials, private scans and the standalone answer-bearing package outside frontend assets.

[Edition tests](../tests/test_original525.py) cover all prompt and solution bindings, all five mock assignments, class filters, stale drafts, expiry, cross-account access, saved chats, older receipts, PostgreSQL persistence and the repeat path. [Browser tests](../frontend/checks/workspace.mjs) drive the real React client. [Runtime rehearsal](../scripts/check_preview_inputs.py) stages the deployment allowlist and exercises the app with outbound access disabled. CI builds the Docker image separately.

Automated checks validate package integrity, scoring against stored keys and application behavior. They do not independently solve every problem or establish expert review. A local run does not establish hosted database health, real Google sign-in, live model reliability or deployment status.

## Local verification

### Step 5

- Across the backend regression runs, 119 distinct tests passed. One test requires the separate private research bank and was skipped. All eight local Chrome suites passed, including a rerun of the 525 journey with the new opt-in and provider outage checks.
- The previous 90-question application and the 525 candidate shared a disposable local PostgreSQL schema during the upgrade rehearsal. The test retained the earlier account and all 90 record signatures. Old marks now count toward the correct chapters. Archived items remain outside new automatic sets.
- Three live Groq adapter calls used short original examples. Two returned useful cited steps and one withheld its answer. Hosted end-to-end generation still needs a release check.

### Step 4

- 112 checks passed across the mentor, practice, exams, PostgreSQL persistence, account and HTTP suites. One private-bank test was skipped. The test client emitted a deprecation warning. All 364 declared aliases resolved to their intended lessons. All 92 card payloads were inspected with an intercepted provider call. No live Groq evaluation was run.
- TypeScript and Vite passed with the pre-existing bundle size warning. The offline rehearsal included 673 allowed inputs and loaded 92 lessons and 525 original exercises. Live Google sign-in and hosted infrastructure were outside this check.
- Chrome passed the student journey at 1366 and 390 pixels, including feedback into chapter lessons, catalogue filters, one-click card opening, chapter practice, typo recovery, opt-in chat history and mock results. The workspace checks included widths from 320 to 1920 pixels. The local database readiness check passed. A fresh session had no saved chat after opening a lesson without opting in.

### Step 3

- The [diagnostic matrix](../tests/test_original525.py) covered 308 new-student plans using four study levels, seven subject combinations and eleven durations from 10 to 60 minutes. The previous descending-ID order averaged 10.09 distinct chapters per plan. The new plan averaged 12.43 with identical subject quotas. Coverage increased in 243 cases, tied in 65 and decreased in zero. Each plan reached the maximum distinct chapters available under its quotas. This checks breadth only. Repeat with `python -m pytest -q -s tests/test_original525.py::test_diagnostic_matrix`.
- The local API and PostgreSQL regression run passed 108 checks. One test requires a separate approved bank with at least 5,001 records and was skipped. Covered cases include lead-topic selection, manual overrides, class changes, same-chapter semantic matching, due review priority, score integrity, expired plans, archive compatibility and rejection of damaged historical data.
- The original edition journey passed in Chrome at 1366 and 390 pixels. The workspace and save-recovery suites passed too. A broad search for “organic” had been narrowed to two exercises with explicit tags. Including matching chapter titles restored 11 results. The Step 1 relevance checks still pass.
- TypeScript and Vite passed. The offline packaging rehearsal allowed 672 source files and served 525 exercises and 35 original lessons. Database readiness and the session preview passed on loopback. One lazy-loaded JavaScript bundle still exceeds 500 kB. The FastAPI test client emitted a deprecation warning. External providers, hosted deployment and independent content quality remain outside these checks.

### Step 1

- The Step 1 FastAPI and PostgreSQL run passed 101 checks and skipped one private-bank count test. After the last vocabulary update, 25 focused checks passed, including the new relevance regression. The runs overlap. The test client emitted a deprecation warning.
- Step 1 repeated the edition, workspace and save-recovery browser suites. A final Explorer check at both widths verified five searches and one unsupported prompt. All eight browser suites had passed on localhost with synthetic accounts before Step 1. The [edition journey](../frontend/checks/original-525.mjs) ran in Chrome at 1366 × 845 for Class 11 and 390 × 844 for Class 12. It checked a deliberately incorrect practice answer (−1), a correct mock answer with the other 74 blank (4/300), saved progress across sign-out, worked solutions and rotation to mock 2. The other suites included interrupted requests, stale saves, themes, accessible loading, sidebar navigation, account flows and simulated Google login.
- TypeScript checking and the Vite production build passed. Vite warned about the size of one lazy-loaded bundle. The isolated runtime rehearsal passed with 671 allowlisted files and outbound access disabled. The local health endpoint reported 525 records and the readiness endpoint confirmed a database connection.
- These checks used a disposable local PostgreSQL schema. Live Google OAuth, Groq, hosted Supabase, Docker CI and Render still need release verification. No private question images or textbook files were required for the public build.
