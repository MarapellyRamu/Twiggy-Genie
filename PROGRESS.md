# Twiggy Genie readiness · 26 December 2026

**[Deployed on Vercel](https://twiggy-genie-blond-gamma.vercel.app)** · GitHub main · Neon PostgreSQL · Groq. Competition submission remains with the participant.

## Requirements traceability

| Requirement | Implementation | Verification | Production status or remaining work |
|---|---|---|---|
| M1 accounts, profiles, isolation | app/db.py, app/main.py, migrations | test_token, test_auth, test_confirm, test_browser on both layouts | Production signup and login checked |
| M2 catalog, cart, lifecycle | app/seed.py, app/commerce.py | test_guards, test_filter_and_reseed, test_swap_and_rollback, test_high | Production cart persistence checked |
| M3 MCP and public token contract | app/tools.py, app/main.py, probe.py | test_protocol runs all eight tools with two concurrent SDK clients. test_cold_start_and_input bypasses ASGI lifespan. Official client probe also passed against the Neon-backed local preview | Public SDK probe passed |
| M4 Genie | app/agent.py, web/main.tsx | test_turns, test_model, test_provider_failure, test_retry, test_double_consent. Live Groq and Neon conversation verified search, budget, quantity, milder replacement and preview | Load testing and provider quotas |
| M5 deterministic safeguards | app/commerce.py, app/db.py, Gate, SAFE | test_confirm, test_constraints, test_guards, test_genie_review_is_distinct, test_high, test_model | Multi-instance load checks |
| M6 evaluation | evaluate.py, tests/baseline.py, artifacts | 40 live cases and separate basic regression. See README for exact runs | Review unavailable cases and deployment performance |
| UI and streaming | web/main.tsx, web/style.css, app/main.py | test_browser at 1280 and 390 pixels, signup, profile edit, logout/login, menu, remove/add, quantity, double approval, timeline, cancellation | Public fresh browser, SSE timing and cold starts |
| Hosting | vercel.json, .python-version, .vercelignore, requirements.txt | Vercel deployment and web/dist build passed. Neon migrations and ingestion verified | Monitor until 31 January 2027 |
| Walkthrough | README.md, ARCHITECTURE.md, AI_USAGE.md, INTERVIEW_PREP.md | Demo and questions reflect code, offline and live evidence | Participant rehearsal and live screenshots |

## Evidence

* Python 3.13.14, Node 24.17.0, official mcp 1.30.0. pip check and frontend TypeScript / Vite builds passed. Alembic upgrade, repeated ingestion and alembic check passed. Local PostgreSQL 17.12 was initialized under the ignored project virtual environment and stopped after tests.
* SQLite suite with fresh isolated Edge contexts passed 24/24 in 44.80 seconds. PostgreSQL suite without browser cases passed 22/22 in 25.52 seconds. These overlap. Five concurrent confirmation calls produced one order. The official client negotiated MCP 2025-11-25 in the local probe.
* Initial ingestion rejected spice 0. Corrected using D0013. Initial mobile selectors matched a hidden cart. Tests now use visible controls. An early high-value browser assertion raced the rendered challenge. Waiting for the warning reproduced the correct two-action flow.
* Authorized Neon direct and pooled hosts matched. Both TLS sessions succeeded. The public schema was initially empty. Alembic applied both migrations. SQL counts verified 120 restaurants, 3,000 dishes and zero orphan dishes.
* Live Groq model discovery and genuine tool calling passed. One five-turn chat against Neon reviewed a spicy vegetarian order, increased D0609 to two portions and swapped to D0621 while preserving quantity. Spice dropped from 3 to 2 and the total changed from ₹682 to ₹818 within the ₹900 limit. Preview succeeded without placement. Observed turn times were 15.5, 9.2, 12.3, 9.6 and 6.4 seconds. These include the local network path to Neon.
* The official 40-case basic regression went from 30 to 34 to 35 passes. Cases 5, 15, 20, 29 and 34 remain strict misses. The application does not relax a saved cap or silently substitute another item. The first live pass scored 25/40. The second full Groq pass scored 34/40 with no detected constraint violations. Case 6 later passed a separate live check. See README and artifacts for evidence and timings.
* Docker Compose configuration validated. Docker daemon offline. No container execution verified. Vercel is the sole intended public host.
* Anonymous public metadata confirmed [MarapellyRamu/Twiggy-Genie](https://github.com/MarapellyRamu/Twiggy-Genie), owner MarapellyRamu, public, main. Git origin matches. Local audit of the index, reachable history and frontend bundles found no pattern or configured secret matches. This is a heuristic scan of reachable local Git objects and index, not a guarantee about arbitrary strings or remote-only history.
* Only project-specific Neon and Groq credentials were used for those services. No friend's credentials or connected services are required. The public endpoints use the Vercel origin above.

## Release gate

Keep the public project accessible through the competition period. Check /health and run probe.py before a demo. Check Groq capacity before relying on model-driven turns.

## Competition description (under 600 characters)

Twiggy Genie lets people find food in six cities, edit a cart and confirm simulated orders through chat or an MCP assistant. I used AI coding assistance to build a React interface, FastAPI commerce API, authenticated MCP tools and PostgreSQL transactions. The backend checks dietary restrictions, allergies, prices and consent before checkout. Next I would improve ambiguous substitutions and validate more conversations with a live model.

## 26 December · cart and routing regression

Production at https://twiggy-genie-blond-gamma.vercel.app served HTML, JS and CSS after the routing update. The FastAPI frontend and Vite build both use web/dist.

Reproduced a persisted ₹343 item being cleared by a ₹100 search. Search-only filters now avoid set_constraints. Explicit additions take precedence over a find prefix. Named dishes, kitchens and exact prices are resolved before ranking. Chat verifies the post-write cart via a separate MCP read before emitting a successful add trace. Checkout still requires its own confirmation.

Local verification passed the production frontend build, 34 tests including fresh desktop/mobile browser contexts, and 32 overlapping backend/security tests on PostgreSQL. See tests/test_cart_chat.py for the new cases.

## 26 December · final production checks

On 26 December 2026, the [public app](https://twiggy-genie-blond-gamma.vercel.app) passed both chat checks on release c89627d. A Bengaluru vegetarian profile with a ₹500 budget and peanut exclusion added one Medu Vada from Chaat Hub 1 at ₹343 with checkout prohibited. A separate cart read confirmed D0006 and order history stayed empty. Asking for chicken biryani under ₹300 then produced a dietary refusal and six compatible alternatives. The original cart stayed intact. After a separate preview and explicit confirmation, cancellation persisted as CANCELLED. A duplicate cancellation returned cannot_cancel.

The frontend build and 45 tests passed, including desktop and mobile browser checks. A second run against PostgreSQL passed 43 overlapping tests without the browser cases. The test client waits for the rate window only after an explicit slow_down rejection. Production limits are unchanged. The release scan reported zero pattern findings. The public SDK probe verified token isolation, the bearer gate, required tool schemas and filtered search.

## Production model update

Vercel redeployed successfully with `GROQ_MODEL=openai/gpt-oss-20b`. Manual production checks confirmed automatic cart addition, budget enforcement and AI recommendations. Groq logs confirmed HTTP 200 responses for GPT-OSS-20B requests.

The project's Groq free tier allows 100 requests per day and 10 requests per minute. At that checkpoint, mild requests could return spicy dishes. The subsequent release caps mild recommendations at level 2. The official evaluation below predates this deployment change.

**Historical official evaluation · 35/40 (87.5%)**. Agent revision c89627d, report committed in 7e2153f. Groq openai/gpt-oss-20b returned usage for all 40 cases. The grader detected zero constraint violations and no premature orders. Cases 5, 15, 20, 29 and 34 missed strict expectations. The run used the official intents, real MCP calls and a freshly seeded local PostgreSQL database with a 5.5-second pause between cases. To repeat it, start the local server with GROQ_MODEL=openai/gpt-oss-20b and run the live harness with --pause 5.5. The 20B report omits the harness's 120B price estimates.

**Earlier 120B evaluation** — The separate `openai/gpt-oss-120b` rerun passed 21 of 40 attempts. Cases 1–24 received model output. Groq returned HTTP 429 for cases 25–40 after the daily request limit was reached. Those cases count as failures.

See [the 20B results](artifacts/live.json) and [the separate 120B attempts](artifacts/live-quota.json). The complete 20B run recorded 31,292 tokens and averaged 1.266 seconds per case including state reads.

## Feature verification from stable revision a1ff5eb

* Built the Vite frontend and ran the full suite once. All 51 tests passed in 168.69 seconds. The overlapping PostgreSQL subset passed 18 tests covering features, API and security. The local Git and frontend scan reported zero pattern findings.
* Edge tests at 390 and 1280 pixels covered the editable voice draft, cancellation, late events, permission denial, manual send, optional playback and typed fallback. Speech APIs were mocked for these tests. Real microphone recognition and audible playback require a device check.
* Tested the five Hinglish examples, budget rejection, ambiguous consent, all four meal categories, read-only recommendations, user-specific ranking and cancellation exclusion. The desktop browser received an out-of-page order through SSE. Only the latest status appears in chat.
* The four spice categories and “kam teekha” passed local checks. Two targeted GPT-OSS-20B chats used real MCP and disposable PostgreSQL. Mild and less-spicy searches each returned six vegetarian, peanut-free results at or below ₹400 with spice levels 1, 0, 2, 2, 1, 0. No cart items or orders resulted.
* The 40-case reports remain unchanged. No full live evaluation was run for this feature revision. Group ordering, weather integrations and competition submission are outside this release.

## Production browser follow-up

Vercel deployed 44c1141. The public SDK probe passed. Edge exposed microphone and playback controls, but an immediate click on a suggestion during cart loading was ignored. Waiting for readiness produced six lunch ideas and “Cart dikhao” confirmed an empty cart. The follow-up disables shortcuts during loading and dictation. The rebuilt frontend passed all four focused browser tests. The 51-test result above applies to 44c1141.

## Conversation release from 56b4524

The stable checkpoint is checkpoint/pre-conversation. Work was isolated on release/conversation. All 58 local tests passed in 212.29 seconds including Edge at 390 and 1280 pixels. The overlapping PostgreSQL subset passed 44 tests. Vite and TypeScript built successfully. A read-only Neon check matched all 120 restaurant IDs and cities and 3,000 dish IDs and kitchen links to the archive.

* Voice Conversation accepts finalized information requests, speaks the response and restarts after playback. Recognition, synthesis and interruptions were simulated. Physical device testing is still needed. Explicit cart changes, cancellation and checkout remain outside automatic submission.
* An initial biryani regression failed. A restaurant name matched the search even when its menu offered only desserts. The revised tests cover actual vegetarian biryani in Hyderabad and separate alternatives in Bengaluru. Both pass. Typo normalization, milder swaps, quantity, cart retention and no automatic placement are covered.
* Two live GPT-OSS-20B requests with the voice flag, real MCP and local PostgreSQL returned six eligible results each with spice levels 1, 0, 2, 2, 1, 0. They used 808 and 845 tokens. Cart and order history stayed empty. The 40-case reports are unchanged and predate this revision.
* Reviewed token scoping, authorization, SQL parameter binding, React text rendering, secret handling, catalog injection, single-use confirmation and duplicate requests. The audit reported zero pattern findings. A separate scan of 72 local project logs and bundle files found no configured secret matches. These checks cannot guarantee absence of arbitrary sensitive data.
* The probe now checks asset contents, HTTP status and MIME types. A regression test rejects a JSON stylesheet served with HTTP 200. Cold-start behavior is tested locally without an ASGI lifespan hook. Free-tier capacity and public uptime require monitoring through 31 January 2027.

### Deployment evidence for 30ad8a2

Production served the same JS and CSS filenames as the build, with HTTP 200 and the expected MIME types on repeat checks. The first readiness assertion during rollout failed before asset logging. Production signup, login, profile persistence, fresh evaluation tokens and two isolated official MCP clients passed. The clients exercised all eight mandatory tools. A synthetic ₹2,058 cart required two approvals. The test rejected missing, foreign, stale and replayed approvals, observed PLACED then ACCEPTED and persisted CANCELLED after a valid cancellation. Repeated cancellation was rejected.

Edge verified the mobile conversation loop using simulated speech, held spoken confirmation, then tested desktop add, Hinglish quantity and dietary rejection. The browser also reported a 404 for the default favicon. The follow-up adds a same-origin SVG. The local refresh check returned HTTP 200 with image/svg+xml and zero console errors. The full suite covers 30ad8a2. The icon-only frontend follow-up keeps the JS and CSS filenames unchanged.

## Voice cart correction from 89d4ec4

Supported voice turns now edit the cart and open a protected preview. Selection uses unique displayed dish IDs, with a separate cart version check. Held drafts allow edits and Send. Close preview and use Resume to continue. Spoken approval and cancellation cannot execute purchase tools.

The full local run passed 64 tests in 267.97 seconds. The affected PostgreSQL run passed 48 in 110.11 seconds. After keeping the milder replacement lookup internal and rechecking its dish at mutation time, nine PostgreSQL tests and both desktop and mobile Edge checkout tests passed again. They checked persisted state, the ₹300 budget refusal, unchanged displayed cards, held approval and explicit local confirmation. Edge used simulated recognition and synthesis. The frontend build passed with dependency directive warnings. The history scan found zero secret patterns.

The historical 35/40 official run evaluated c89627d, recorded in 7e2153f. This correction did not rerun the live benchmark or change the reports.
