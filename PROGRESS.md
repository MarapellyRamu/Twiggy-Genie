# Twiggy Genie readiness · 26 December 2026

**Neon and Groq verified. Public release pending. No push, Vercel deployment or competition submission.**

## Requirements traceability

| Requirement | Implementation | Verification | Remaining |
|---|---|---|---|
| M1 accounts, profiles, isolation | app/db.py, app/main.py, migrations | test_token, test_auth, test_confirm, test_browser on both layouts | Verify production |
| M2 catalog, cart, lifecycle | app/seed.py, app/commerce.py | test_guards, test_filter_and_reseed, test_swap_and_rollback, test_high | Production ETA and persistence smoke check |
| M3 MCP and public token contract | app/tools.py, app/main.py, probe.py | test_protocol runs all eight tools with two concurrent SDK clients. test_cold_start_and_input bypasses ASGI lifespan. Official client probe also passed against the Neon-backed local preview | Public Vercel URL and independent external check |
| M4 Genie | app/agent.py, web/main.tsx | test_turns, test_model, test_provider_failure, test_retry, test_double_consent. Live Groq and Neon conversation verified search, budget, quantity, milder replacement and preview | Public streaming, production load and provider limits |
| M5 deterministic safeguards | app/commerce.py, app/db.py, Gate, SAFE | test_confirm, test_constraints, test_guards, test_genie_review_is_distinct, test_high, test_model | Production configuration and load checks |
| M6 evaluation | evaluate.py, tests/baseline.py, artifacts | 40 live cases and separate basic regression. See README for exact runs | Review unavailable cases and deployment performance |
| UI and streaming | web/main.tsx, web/style.css, app/main.py | test_browser at 1280 and 390 pixels, signup, profile edit, logout/login, menu, remove/add, quantity, double approval, timeline, cancellation | Public fresh browser, SSE timing and cold starts |
| Hosting | vercel.json, .python-version, .vercelignore, requirements.txt | Vercel schema and frontend public build passed. Neon migrations and ingestion verified | Authorized Vercel setup, deploy, monitor until 31 January 2027 |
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
* Only project-specific Neon and Groq credentials were used for those services. No friend's credentials or connected services are required. The public application URL and both production endpoints are unavailable pending authorization.

## Release gate

Only use participant-owned accounts and free capacity. Enter secrets privately as described in README. Neon provisioning and live model evaluation are complete. Verify the participant's GitHub and Vercel identities before using their accounts. Push main normally as MarapellyRamu. Deploy through the participant's Vercel account. Verify public HTML, /health, /api/eval/token and /mcp with probe.py and a fresh browser. Update evidence with the actual URL and metrics. Keep the project accessible through the required date.

## Competition description (under 600 characters)

Twiggy Genie lets people find food in six cities, edit a cart and confirm simulated orders through chat or an MCP assistant. I used AI coding assistance to build a React interface, FastAPI commerce API, authenticated MCP tools and PostgreSQL transactions. The backend checks dietary restrictions, allergies, prices and consent before checkout. Next I would improve ambiguous substitutions and validate more conversations with a live model.

## 26 December · cart and routing regression

Production at https://twiggy-genie-blond-gamma.vercel.app served HTML, JS and CSS after the routing update. The FastAPI frontend and Vite build both use web/dist. The earlier release gate above describes the pre-deployment checkpoint.

Reproduced a persisted ₹343 item being cleared by a ₹100 search. Search-only filters now avoid set_constraints. Explicit additions take precedence over a find prefix. Named dishes, kitchens and exact prices are resolved before ranking. Chat verifies the post-write cart via a separate MCP read before emitting a successful add trace. Checkout still requires its own confirmation.

Local verification passed the production frontend build, 34 tests including fresh desktop/mobile browser contexts, and 32 overlapping backend/security tests on PostgreSQL. See tests/test_cart_chat.py for the new cases.
