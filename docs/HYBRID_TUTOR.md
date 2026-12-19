# JEE Sense AI · local hybrid tutor

## Student workflow

The bank is image-first. The API checks ownership, the saved attempt snapshot and current approved image. Timed exams block study help. Pre-submission hints, conceptual checks and chapter guidance work without a vision model.

Use the same cookies as the attempt. All endpoints below share the prefix `/api/v1/mock/attempt/{token}/tutor/{rid}`. See [student routes](STUDENT_PAGE_API.md) for the practice and exam contracts.

| Request | Use |
|---|---|
| GET ?stage=hint | Show the original cue or authored checkpoint. Read scope and checkpoint_available. |
| GET ?stage=steps | Show the available strategy and follow-up prompt. |
| POST /checkpoint | Check a zero-based choice. |
| GET /related | Get same-topic practice from local embeddings when suitable matches exist. |
| GET ?stage=solution | Read submitted results and explanation availability. This call never triggers generation. |
| POST /generate | After submission, reuse a solution or start a background job. No request body. |
| POST /ask | Send a JSON question string in the question field. Supported intents include hints, steps, related practice, answers and a numbered step from a submitted solution. |

Example browser integration after submission, using same-origin requests.

```javascript
const path = "/api/v1/mock/attempt/" + encodeURIComponent(token) + "/tutor/" + encodeURIComponent(rid)
const start = await fetch(path + "/generate", { method: "POST" })
if (!start.ok) throw new Error((await start.json()).detail)
const job = await start.json()
if (job.state === "running") {
  // Poll only while this screen is open. Stop once generation_state changes.
  // Use GET ?stage=solution every 5–10 seconds with backoff.
}
```

Read state from the generation response and generation_state from the solution response. Render explanations as plain text. Do not expose the draft database to a browser. When an explanation is missing, the printed key, original question and related practice remain useful. Never label a chapter strategy as a worked solution.

| State | Display and retry behavior |
|---|---|
| existing | A previously checked solution is available immediately. |
| approved | A locally reviewed explanation is available. The solution response includes the model digest. |
| missing | Offer to request a solution. |
| running | A job is processing. Duplicate requests share the job. |
| busy | Another question is processing. No new job was queued. Retry later. |
| pending_review | Two outputs passed automated checks. Stop polling and explain that review is pending. |
| held or protected | An output, key, prior decision or evidence check prevents release. Use the printed key only when offered. |
| unavailable | Inference or memory is unavailable. The request endpoint returns a reason and retry_after in seconds. |
| retry | The worker lease expired. POST /generate can claim it again. |

The application deliberately requires review for new solutions. Automatic agreement is inadequate for publication. Students cannot promote a draft. Numbered step requests return an approved line verbatim. The tutor does not provide unconstrained generated chat.

## Inference and verification

Ollama must be running on 127.0.0.1 port 11434 with the locally installed qwen3-vl:4b model. The backend never pulls models, uses external services, follows redirects or supplies account or student data to the model. It sends a new PNG containing only the question pixels, padding for thin strips and a fixed problem-type prompt. A scanned question may itself contain printed clues. The printed key file, stored answer, saved response, user message and student identity are excluded.

Two separate requests use the same model with different prompts and seeds. These are correlated checks. Structured outputs are validated for shape, bounded size and legibility. Both final answers must match each other and the approved key. MCQ answers are exact printed option numbers. Decimal answers use exact numerical equality. Ambiguous notation, unexpected units and partial output fail closed. The arithmetic inspector checks a narrow subset of explicit numeric equalities and consecutive simple linear assignments with exact rational arithmetic. Unsupported expressions are skipped. No generated expression is executed. The checks do not establish conceptual correctness.

A single worker lease limits local inference across server processes. A crashed worker may be retried after 600 seconds. Transient failures have a 60-second cooldown. On Windows the backend checks available physical and committed memory before cold load. It declines new jobs below 5 GiB and requests CPU mode below 10 GiB. These are conservative thresholds for this machine. They cannot reserve memory against other programs. Run the full bank tests separately from inference. The second pass asks Ollama to unload the model after use.

## Operator review

From the project root, inspect the queue and one record.

```powershell
.venv/Scripts/python.exe -B -X utf8 -m scripts.review_tutor list
.venv/Scripts/python.exe -B -X utf8 -m scripts.review_tutor show RECORD_ID
```

Open the displayed source and key images. Independently solve the problem, check transcription, diagrams, qualifiers, signs, units, rounding, all stated intermediate equalities and the final option. Inspect the selected draft literally, as the student will see its steps. Never approve an ambiguous item. For a pending review only, select one complete correct response by number. Replace the uppercase placeholders below.

```powershell
.venv/Scripts/python.exe -B -m scripts.review_tutor approve RECORD_ID --ticket TICKET --reviewer REVIEWER --candidate 2
```

To reject a pending draft or revoke an approval, obtain a fresh ticket with show, then run the command below. A held draft cannot be approved by this tool. Corrected material must go through a new evidence review.

```powershell
.venv/Scripts/python.exe -B -m scripts.review_tutor reject RECORD_ID --ticket TICKET --reviewer REVIEWER
```

The shared cache lives in output/tutor-cache/tutor-v1.sqlite3. It stores no student identifiers. Protect local file access as for other trusted review ledgers. It contains model outputs and reviewer attribution. Keys bind the record, question type, subject, paper, number, both source hashes, printed answer, model tag, prompt revision and policy version. The model digest and approval checksum are retained. Changing the underlying question or key invalidates reuse. Approval checksums detect accidental corruption, not a malicious database administrator. Existing curated material and quality holds take precedence.

Testing uses `.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/test_hybrid_tutor.py`. These unit tests use controlled responses. Real-model runs must be evaluated independently. Do not infer bank-wide accuracy from the pilot.

## Pilot observations

Small diagnostic sample of short historical questions selected by image height. These measurements are not a representative evaluation. The model used the local Ollama Qwen3-VL 4B digest a1b29c246319cdcb1f3842f36d29f198f737c0cf516ba1bcba34b1b974e87980.

| Record | Observation |
|---|---|
| 42b3cce9ae5d4094-Q022 | Two CPU passes returned 58. The original scan, printed key and a separate SymPy integral check agreed. Codex selected the second draft after checking the explanation. The two-pass CPU job took 158.5 seconds. A new guest retrieved the reviewed explanation in about 0.3 seconds in the in-process API test. |
| e69031676f2822c3-Q004 | The MCQ job produced invalid output. The cache retained a hold. No generated explanation was returned. |
| fd67d4e62a166138-Q055 | A diagnostic pass returned the right oxidation number with a wrong algebraic step. A regression test reproduces the contradiction. Neither diagnostic draft was published. |
| fd67d4e62a166138-Q022 | Two diagnostic answers matched the printed value, but these drafts were not approved for publication. |
| 2be76117abbb526c-Q085, fd67d4e62a166138-Q051, 22aac175f7b9b128-Q084 | Incomplete, rejected or unavailable diagnostic passes. No approvals. |

Overlapping GPU testing and regression tests caused a Windows allocation failure. Serial execution and CPU inference succeeded for the work integral. This is a local pilot, with no guarantee that all question types will yield usable drafts. The API exposes existing solutions, local approvals, and missing or held content separately.

