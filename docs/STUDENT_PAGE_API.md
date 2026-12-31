# Student API

Use relative paths under `/api/v1/mock`. Follow the [local setup](SETUP.md), then inspect the [interactive API](http://127.0.0.1:8000/docs) or [OpenAPI schema](http://127.0.0.1:8000/openapi.json) for the server you actually started.

The preview serves original exercises. The private bank can supply additional printed evidence and layout metadata. Use `GET /overview` and `GET /assistant/capabilities` to decide which controls to enable. See the [assistant contract](PREVIEW_MENTOR.md) for topic support and generation limits.

## Browser setup

Use relative URLs from the same origin. For a separate frontend dev server, proxy /api to the backend and preserve the incoming Host and Origin. A file preview or a different port making direct fetch calls will fail origin checks. Use one hostname throughout. Include cookies, never put credentials into URLs, and render notes as text.

Call GET /profile once before parallel guest requests to establish a single guest cookie. Guest data lives in SQLite on this installation. Accounts use PostgreSQL. Use the returned version for full document replacement and the returned revision for attempt edits. An HTTP 409 can mean stale data, unavailable content, insufficient matches, an active exam or a locked result. Read detail and refetch before retrying. Handle 401 by signing in, 422 by correcting inputs and 503 by retaining unsaved work. Use GET /account/me to detect expired sessions.

## Pages

| Round | Page | Calls and behavior |
|---|---|---|
| 01 | Homepage | GET /overview returns current approved record, distinct image, key, option target, subject, year, chapter and content counts. Use records for the headline. Distinct images do not establish unique question wording. |
| 02 | Authentication | POST /account/register or /account/login with password and exactly one of email or username. GET /account/me. POST /account/logout with optional ?everywhere=true. |
| 03 | Onboarding | GET /profile then PUT /profile with full edited object. Set onboarded=true. GET /dashboard for the resulting plan. POST /practice with use_plan=true to launch it. |
| 04 | Dashboard | GET /dashboard returns settings, plan, latest unfinished attempt, bookmarks, 30-day performance and scheduled tasks. GET /recommendations and POST /recommendations/{rid} use existing personalized recommendations. |
| 05 | Explorer | GET /library?mode=hybrid&q=capacitor&offset=0&limit=6 supports subject, chapter (ID), kind, year and worked. GET /library/{rid}/image returns the original PNG. GET /library/{rid}/layout supplies image coordinates. GET /papers lists bookmarks. |
| 06 | Practice | POST /practice with filters or ordered ids. GET /attempt/{token}, GET /attempt/{token}/image/{rid}, PUT /attempt/{token}/answers?revision=0 and POST /attempt/{token}/submit?revision=1. |
| 07 | Study assistant | POST /assistant with a question string for retrieval, study planning or performance. Use the attempt tutor routes below for individual questions. |
| 08 | Timed exam | GET /exams/config for the available fixed format. POST /exams, then GET /attempt/{token}. PUT /exams/{token} saves progress. Submit as below. |
| 09 | Results | GET /attempt/{token}/results for marks, accuracy, subjects, chapters and question breakdown. GET /attempt/{token}/review for checked solutions where available. GET /attempt/{token}/key/{rid} returns a printed key PNG after submission. GET /performance?days=30 accepts 0, 7 or 30. |
| 10 | Mistakes | GET /mistakes with optional subject, chapter, reason, resolved, limit and offset. PUT /mistakes/{token}/{rid} saves version, reason, note and resolved together. Reason options come from the list response. POST /practice with one ID to retry the same image. |
| 11 | Revision | GET /planner groups day 0, 1 and 7 tasks by Asia/Kolkata calendar date. POST /attempt/{source}/revision/{rid}/{day} starts or resumes an eligible drill. GET /revision remains supported. |
| 12 | Settings | GET and PUT /profile. POST /account/import after explicit user consent. Password and recovery routes below. |
| 13 | History | GET /history?mode=exam&status=completed&offset=0&limit=20 returns total and items. Modes are practice, revision and exam. States are completed, pending and expired. Resume an expired exam to finalize its saved draft. |

## Account and personal data

Email is a case-insensitive login identifier. No ownership verification or mail delivery is configured. The response field username contains the chosen identifier. Usernames are 3–32 letters, digits or underscores. Passwords are 15–128 characters. Use POST /account/recovery-code with current_password to create a single-use recovery code. Display it once and ask the student to store it privately. Never log it. Only the digest is stored. POST /account/reset-password takes email or username, code and new_password. PUT /account/password takes current_password and new_password. Both changes revoke all sessions and recovery codes. A student without a saved code needs their current password.

GET /account/me returns available guest attempts and optionally documents. POST /account/import is a one-time transfer per guest cookie. Account documents win if a guest profile or paper already exists for the same key. documents_seen counts examined documents including collisions. Do not promise a merge of conflicting notes.

Example profile replacement after reading the initial version.

```json
{"version":0,"display_name":"Student","target_year":2027,"target_score":220,"level":"12","subjects":["Physics","Chemistry","Mathematics"],"minutes":30,"theme":"system","reduced_motion":false,"text_scale":100,"onboarded":true}
```

GET and PUT /papers/{rid} use a separate version per student and image. Store strokes as arrays of normalized x,y pairs in [0,1]. A paper accepts at most 200 strokes, 5,000 points and 4,000 characters of notes. GET /papers?bookmarked=false includes annotated papers too.

```json
{"version":0,"bookmarked":true,"note":"Check the units","strokes":[[[0.2,0.35],[0.28,0.41]]]}
```

## Practice and timed attempts

POST /practice accepts a filter request like the following. If ids is supplied its order and length determine the set. If use_plan is true the profile determines subject counts at one question per 2.5 minutes. The sampler excludes duplicate image hashes within each set. unseen also excludes images in previous attempts, including drafts. guided and worked filter by available content. A shortage returns 409 and creates no attempt.

```json
{"count":6,"subject":"Physics","kind":"MCQ","unseen":true,"worked":false}
```

Use attempt_id as token and record_id as rid. Practice draft writes replace the entire map of record IDs to answer strings. Omitting an answer clears it. MCQs use printed option numbers 1 through 4. Keep numerical answers as strings. Read revision from each successful save.

Timed sessions use server seconds, zero-based indices and one supported blueprint with 20 MCQs and 5 integer questions per subject. Use the previous save revision. Every answered position must be visited. The timer continues while disconnected. Send the following shape to PUT /exams/{token}.

```json
{"revision":0,"answers":{},"flagged":[0],"visited":[0,1],"position":1}
```

Wait for the last successful draft save before POST /attempt/{token}/submit?revision=N with no body. Server grading gives +4, −1 or 0 using the key for the selected bank. Expired exams use the last saved answers. Repeating submission returns the same result. Accuracy is a percentage over answered items, or null if none. Resolving a note leaves the scheduled learning checks intact. Unmapped chapters have no inferred substitute.

## Tutor and evidence

Use GET /attempt/{token}/tutor/{rid}?stage=hint. Stages are hint, steps and solution. Honor scope (question, chapter or general), guided and worked. Use checkpoint_available to enable the quiz. Use checkpoint_scope to distinguish chapter practice from a question-specific check. POST /attempt/{token}/tutor/{rid}/checkpoint with a zero-based choice integer. The solution stage requires submission. A null explanation is expected when only the printed key is available. Do not present a generic or chapter prompt as a solved question. The [earlier local hybrid tutor](HYBRID_TUTOR.md) requires private inputs. The preview disables this per-question generation route. GET requests never launch inference. Show only the returned approved explanation. A pending review can take longer than a student session. Hide tutor controls during timed exams.

The layout endpoint returns size [width,height] and options in printed order. Each box is [left,top,width,height] in original crop pixels. Scale by the displayed image dimensions, allowing for any object-fit padding. Tutor region uses the same coordinates. Keep numbered answer controls for keyboard access and missing targets. Targets mark printed labels and are automatically located. Key PNGs require the owner, matched hashes and a submitted attempt.

Use `GET /overview` for current counts. In Original 525, `historical_importance` contains 54 chapter summaries based on 11,125 mapped historical entries for 2020–2026. Its `records` field is the historical sample size. The enclosing `records` field is the playable inventory. Each chapter's `score` is a fractional share within the subject. The earlier edition retains the 4,393-record sample.

For Original 525, `GET /recommendations` includes `reason`, `similarity`, `priority_boost` and `importance` (rank, chapters, share, percentile and period) on each suggestion. The boost is capped at 0.03. `POST /dashboard/preview` can return a student-facing `priorityNote`. Use the returned token for `POST /dashboard/start`. If the server reports a changed plan, preview again. See [ranking and review scope](ORIGINAL_525.md#step-3--chapter-importance-and-personalised-practice).

Layout generation with `python -B -m scripts.student_layouts` applies only to the earlier private image bank.

## Verification

Use the [preview test commands](SETUP.md) and a development database. Run the private bank integration tests only when the matching paper assets are present.
