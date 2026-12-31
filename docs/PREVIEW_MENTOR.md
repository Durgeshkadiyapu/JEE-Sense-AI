# JEE Sense integration preview

Use https://jee-sense-preview.onrender.com as the upstream. Serve the frontend and API through one origin. Forward /api/v1/mock/ through a server-side proxy, preserve cookies, validate browser origins at the proxy, and use HTTPS. Do not put credentials in JavaScript.

The [Original 525 build](ORIGINAL_525.md) serves 150 practice exercises and five full papers. The preview implements real attempt creation, scoring, account-backed persistence, exam guards, revision and personalized mentor decisions. The mentor retrieves original concept cards by supported phrases. The optional Groq integration uses original study cards. The public mentor uses 92 original topics across 54 project chapters. Signed-in students can opt into saving concept conversations. Private textbooks and scans stay out of the build. Label the source as an original study card.

## Endpoints

Use the prefix /api/v1/mock for these paths. Check /docs for the schemas.

- GET /assistant/capabilities lists the topics and supported features. The additive `catalog` contains topic, aliases, subject, chapter and chapterId. Older clients can continue using `topics`. No lesson answers or exercise keys are included.
- POST /assistant/mentor accepts {"question":"Explain inertia"}. Display lesson, example, check and answer when provided. Match lesson.evidence_id to references.evidence[].id. An unsupported topic can request clarification.
- POST /assistant/mentor/next accepts {"subject":"Physics","minutes":15}. Show the suggested action and any preview before starting practice.
- GET /assistant/mentor/feedback/{token} uses the attempt ID after submission. A different account cannot access that feedback. Current mistakes in Original 525 include a chapterId when a valid mapped chapter exists. The client can open `#coach/review/<chapterId>` to filter lessons for that chapter.
- To practise after a lesson, send its chapterId and chosen minutes to POST /dashboard/preview. Keep the plan visible before sending the returned token and a new requestId to POST /dashboard/start. An empty or stale preview cannot start a session.

The mentor and chat routes require the signed-in session cookie. On 401 prompt for sign-in. On 409 finish the active exam or submit the practice attempt. On 422 check the request. Chat version conflicts return 409 and require a refresh. On 429 observe Retry-After. Keep the X-Request-ID for troubleshooting. Do not log student prompts, cookies or answer keys.

Health checks are GET /healthz for the original bank and release commit and GET /readyz for the database schema. Preview guest history is temporary. Use signed-in accounts to test persistence across service restarts.

## Saved concept chats

Check `saved_chats` in the capabilities response. Leave saving off until a student selects it. Send `save_chat: true` with a concept question to save a new chat. Use the returned `chat_id` and `version` with that flag to append. Only a successful concept lesson is stored. Planning, feedback and unsupported questions stay out of the thread. A saved chat contains up to 12 recent student questions and their replies, with up to 20 chats per account.

- `GET /assistant/chats` lists the signed-in student's conversations.
- `GET /assistant/chats/{chat_id}` opens a conversation.
- `DELETE /assistant/chats/{chat_id}?version=N` deletes the selected version after confirmation.

Saved chats are a reading history. The provider receives no chat history. Turning saving off stops new entries and retains earlier entries until deleted. Active timed exams block access.

## Optional Groq explanations

Read GET /api/v1/mock/assistant/capabilities. external_generation reports configuration, not provider availability. Default the Generate with Groq option to off. Explain that the selected topic and original lesson material will be sent to Groq. Student-entered text, profile, history and answers are excluded from the outbound request.

After explicit opt-in, send POST /api/v1/mock/assistant/mentor with the signed-in session and this body.

```json
{"question":"Explain inertia","generate_from_card":true}
```

For a supported topic, keep lesson visible. If tutor.status is generated, label tutor.steps as AI-generated and display each explanation as plain text. Match each step id to references.evidence[].id and show the quote. Citation validation and arithmetic checks cannot guarantee factual correctness. verified is false.

If suggestions is present, show up to three suggested topics as choices. The local search combines BM25 with spelling and terminology matching. A spelling correction cannot authorize a provider call. Only after the student selects one, ask to explain the selected topic. Ambiguous matches never trigger generation automatically. Study planning and feedback remain local to the app. If tutor is absent or generation is withheld, keep the original lesson or clarification. Respect any retry_seconds. Do not retry automatically.

The gateway permits two simultaneous calls, up to six per owner and 30 overall per rolling minute per process. Identical accepted results can be reused for 120 seconds within one account. The signed-in API also has a separate database-backed throttle. Set GROQ_API_KEY only in the service environment. Removing the key and redeploying disables generation while preserving card retrieval.
