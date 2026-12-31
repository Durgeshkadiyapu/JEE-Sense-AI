# Original 525 release checks

**Local verdict** — Ready for a controlled deployment rehearsal. This report describes the 525 candidate. It makes no assertion about which version is serving traffic.

## Upgrading an existing student

A test process ran the previous 90-question app from Git revision `fadd29cf7c8e70b9ad9a44c2bff125f569e1ec3e`. A second process opened the same disposable local PostgreSQL schema with the 525 candidate. Both used the same temporary session secret. This covered application data compatibility on the current schema. A hosted database may have a different schema or configuration.

| Check | Result |
| --- | --- |
| Previous catalogue | All 90 IDs, paper hashes, pixel hashes, answers, types and subjects matched the archive. |
| Identity | A pre-upgrade session worked. Signing out blocked the old receipt. Password login restored the preferred name, class, study time and onboarding status. |
| Practice and notebook | A completed two-question session retained 3 marks, its review and key. Bookmarks, notes and drawing strokes survived. Unfinished practice could be completed. |
| Mock transition | The existing mock retained its answer, position, flag and question image. Submitting earned 4 marks. The next new mock started at paper 1 of the five-paper rotation. |
| Revision | The historical mistake retained its chapter. Completing its scheduled retry cleared the due count. |
| Isolation | Another account saw no old notes, revision items or completed sessions. Its requests for the original student's attempt and notebook item returned 404. |

The first regression run reproduced a dashboard showing **1 due question across 0 chapters**. Performance also looked up historical marks in the active catalogue. Both now resolve historical IDs against the checked archive. Fresh selections still use the active catalogue. A legacy item lacks a verified school year, so its marks appear in overall history and stay out of class-specific recent accuracy. Students can still revisit their own earlier work.

The [edition tests](../tests/test_original525.py) cover the reporting regression, owner isolation, reserved questions, revision and concurrent views. Four synthetic accounts submitted the same exercise with different outcomes and read their own feedback concurrently. Each account saw the right score and revision count. This was a functional concurrency check. Hosting capacity and sustained throughput remain unmeasured.

## Identity and privacy

- The installed Google verification library processed locally signed synthetic credentials using an offline certificate response. Checks covered the audience, issuer, expiry, browser nonce, verified email, session issuance, replay after sign-in, logout and a simulated provider outage. Other tests covered account linking, password confirmation and transaction rollback. The Chrome checks simulated Google Identity Services. A real Google sign-in on the deployed origin is outstanding.
- The HTTP tests exercised response caching, log redaction, origin checks, body limits, timeouts, rate limiting and incomplete startup. The mentor tests exercised opt-in, account-specific caching, cache expiry, quota renewal and recovery after repeated timeouts. Local admission limits are per process.
- The public package rehearsal checked 673 allowed source files and loaded 525 exercises and 92 original lessons offline. The Docker build in CI must still verify the actual container context.

## Three live Groq checks

The adapter used `openai/gpt-oss-120b` with one original topic and a short worked example per request. No student messages, answer keys, scans or textbook excerpts were sent. The deployed student workflow normally has more evidence available, including the original explanation. These three calls checked the adapter with limited evidence.

| Subject | Topic | Elapsed | Observed outcome |
| --- | --- | ---: | --- |
| Physics | Projectile flight time | 2,511 ms | Cited steps correctly distinguished 1.5 seconds of ascent from 3 seconds of flight. |
| Chemistry | Coordination number | 1,779 ms | The model reported insufficient evidence. The example alone states that the ligands provide six donor atoms. No generated explanation was accepted. |
| Mathematics | Counting a union | 1,256 ms | Cited steps correctly removed the overlap and obtained 24. |

Two useful responses in three calls give too little evidence to estimate accuracy. The Chemistry response does not isolate whether the model, prompt or evidence selection caused the abstention. A simulated provider abstention preserved the original explanation, example and source. An additional browser check simulated loss of provider access after opt-in. Students could still read the original coordination-number example. Generated text remains marked unverified.

## Sampled question review

The [selector](../scripts/select_original_audit.py) reproduces the sample from the candidate manifest. It uses per-subject seeds and verifies PNG file hashes. The reviewer recorded answers from question images before comparing the keys and worked steps. The local ledger binds each decision to its record ID, image digest, pixel digest, solution digest and answer. This was an AI review with the answers hidden during solving. It provides no independent human certification.

| Subject | Sample IDs | Key matches |
| --- | --- | ---: |
| Physics | P06, P114, P03, P60, P153, P29, P105, P89, P75, P120 | 10/10 |
| Chemistry | C155, C49, C34, C67, C52, C110, C21, C69, C91, C97 | 10/10 |
| Mathematics | M165, M21, M160, M04, M92, M20, M30, M10, M121, M141 | 10/10 |

The sample contained 30 different chapters, 15 questions per class, 12 practice items and 18 items across all five mock papers. It included 21 multiple-choice and nine numerical items. All 12 figures received visual inspection, including the graph-choice item. No blocking discrepancy was found. The side labels on M30 could be clearer, though the stem states both lengths explicitly. Estimated difficulty was 14 easy, 15 moderate and one challenging. These estimates have no student calibration. The remaining 495 items were outside this review.

| Evidence | SHA-256 |
| --- | --- |
| Step 5 manifest before line-ending normalization | `8f77c5b4b22af746f7e21017957caff751391845349cf5dbd08b478058500ce9` |
| Release manifest after LF normalization | `add7ca208e1dc4f95d1fb4e84bef0308536719f37d2d40ffaf8a158b309a6882` |
| Answer-blind submission | `e80cefb37f1e32fd8a6d06fc6554c9074c820eb354e17551753657f9bc4a71e1` |
| Decision ledger | `d9c3387b037ac17167a2a6b30724afbe67f1167cc389eb3844f19b1b9276cdd1` |

The release generator writes LF line endings on every platform. The scores file previously used Windows line endings locally and Git normalized them on checkout. The only change to the manifest was the digest of the identical parsed scores. The 525 question entries, keys, worked steps and image hashes are unchanged.

## Verification and remaining release work

Across the main API, PostgreSQL and follow-up test runs, 119 distinct tests passed. The single skip was `tests/test_student_pages.py::test_real_bank`, which requires the private research bank. The current Starlette test client emitted an HTTPX deprecation warning. TypeScript and Vite passed. Vite flagged the deferred observatory bundle at 520.99 kB before gzip.

All eight [Chrome suites](../frontend/preview_smoke.py) passed locally. The [525 journey](../frontend/checks/original-525.mjs) passed again with provider outage coverage at 1366 × 845 and 390 × 844. It exercised both classes, concept search, practice autosave, grading, the mistake notebook, revision, mentor, mock results, logout and login. Other suites checked stale writes, lost responses, accessible navigation and themes.

For local reproduction, use the [setup guide](SETUP.md), a disposable PostgreSQL database and the backend workflow test list. Run the frontend build, `python scripts/check_preview_inputs.py frontend/dist` and `python frontend/preview_smoke.py`. These checks require no live provider credentials.

Before calling the 525 release live, verify the actual Docker image, Supabase schema and backup, Render revision and readiness, Google sign-in on the deployed origin and a consenting test account's saved work after a restart. Confirm opt-in generation on that service under a separate live request budget. Keep the prior release available for rollback.
