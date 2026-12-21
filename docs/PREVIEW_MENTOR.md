# JEE Sense integration preview

Use https://jee-sense-preview.onrender.com as the upstream. Serve the frontend and API through one origin. Forward /api/v1/mock/ through a server-side proxy, preserve cookies, validate browser origins at the proxy, and use HTTPS. Do not put credentials in JavaScript.

This build serves 90 generated original exercises. The preview implements real attempt creation, scoring, account-backed persistence, exam guards, revision and personalized mentor decisions. The mentor retrieves original concept cards by supported phrases. There is no live LLM, textbook search, scanned paper or persistent chat in this release. Label the source as an original study card.

## Endpoints

Use the prefix /api/v1/mock for these paths. Check /docs for the schemas.

- GET /assistant/capabilities lists the topics and supported features.
- POST /assistant/mentor accepts {"question":"Explain inertia"}. Display lesson, example, check and answer when provided. Match lesson.evidence_id to references.evidence[].id. An unsupported topic can request clarification.
- POST /assistant/mentor/next accepts {"subject":"Physics","minutes":15}. Show the suggested action and any preview before starting practice.
- GET /assistant/mentor/feedback/{token} uses the attempt ID after submission. A different account cannot access that feedback.

All three mentor routes require the signed-in session cookie. On 401 prompt for sign-in. On 409 finish the active exam or submit the practice attempt. On 422 check the request and disable chat persistence. On 429 observe Retry-After. Keep the X-Request-ID for troubleshooting. Do not log student prompts, cookies or answer keys.

Health checks are GET /healthz for the original bank and release commit and GET /readyz for the database schema. Preview guest history is temporary. Use signed-in accounts to test persistence across service restarts.
