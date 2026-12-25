# Twiggy Genie readiness · 25 December 2026

**Incomplete. Local verification succeeded. No production deployment, push or competition submission.**

## Requirements traceability

| Requirement | Implementation | Verification | Remaining |
|---|---|---|---|
| M1 accounts, profiles, isolation | app/db.py, app/main.py, migrations | test_token, test_auth, test_confirm, test_browser on both layouts | Verify production |
| M2 catalog, cart, lifecycle | app/seed.py, app/commerce.py | test_guards, test_filter_and_reseed, test_swap_and_rollback, test_high | Production ETA and persistence smoke check |
| M3 MCP and public token contract | app/tools.py, app/main.py, probe.py | test_protocol runs all eight tools with two concurrent SDK clients. test_cold_start_and_input bypasses ASGI lifespan. Local probe passed | Public Vercel URL and independent external check |
| M4 Genie | app/agent.py, web/main.tsx | test_turns, test_model, test_provider_failure, test_retry, test_double_consent. Basic and mocked only | Live Groq conversation, swap, budget, recommendations and error behavior |
| M5 deterministic safeguards | app/commerce.py, app/db.py, Gate, SAFE | test_confirm, test_constraints, test_guards, test_genie_review_is_distinct, test_high, test_model | Production configuration and load checks |
| M6 evaluation | evaluate.py, tests/baseline.py, artifacts | 40 offline cases, 34 passed. Zero live cases. See README | At least 25 genuine cases and individual review |
| UI and streaming | web/main.tsx, web/style.css, app/main.py | test_browser at 1280 and 390 pixels, signup, profile edit, logout/login, menu, remove/add, quantity, double approval, timeline, cancellation | Public fresh browser, SSE timing and cold starts |
| Hosting | vercel.json, .python-version, .vercelignore, requirements.txt | Vercel schema and frontend public build passed. Local PostgreSQL only | Authorized Neon and Vercel setup, deploy, monitor until 31 January 2027 |
| Walkthrough | README.md, ARCHITECTURE.md, AI_USAGE.md, INTERVIEW_PREP.md | Demo and questions reflect code and offline evidence | Participant rehearsal and live screenshots |

## Evidence

* Python 3.13.14, Node 24.17.0, official mcp 1.30.0. pip check and frontend TypeScript / Vite builds passed. Alembic upgrade, repeated ingestion and alembic check passed. Local PostgreSQL 17.12 was initialized under the ignored project virtual environment and stopped after tests.
* SQLite suite with fresh isolated Edge contexts passed 19/19 in 27.54 seconds. PostgreSQL suite without browser cases passed 17/17 in 9.21 seconds. These overlap. Five concurrent confirmation calls produced one order. The official client negotiated MCP 2025-11-25 in the local probe.
* Initial ingestion rejected spice 0. Corrected using D0013. Initial mobile selectors matched a hidden cart. Tests now use visible controls. An early high-value browser assertion raced the rendered challenge. Waiting for the warning reproduced the correct two-action flow.
* Basic regression improved from 30/40 to 34/40. Cases 5, 6, 15, 20, 29 and 34 remain unsuccessful. Final baseline averaged 2.625 MCP tool results and 0.3339 seconds per case, zero flagged violations, zero model tokens and zero provider cost. No live success rate exists.
* Docker Compose configuration validated. Docker daemon offline. No container execution verified. Vercel is the sole intended public host.
* Anonymous public metadata confirmed [MarapellyRamu/Twiggy-Genie](https://github.com/MarapellyRamu/Twiggy-Genie), owner MarapellyRamu, public, main. Git origin matches. Local pattern audit found no matching secrets. This is a heuristic scan of reachable local Git objects and index, not a guarantee about arbitrary strings or remote-only history.
* No third-party identity used for provisioning. No friend's credentials or connected services are required. The public application URL and both production endpoints are unavailable pending authorization.

## Release gate

Only use participant-owned accounts and free capacity. Enter secrets privately as described in README. Confirm account ownership, Neon project and permission to migrate and seed. Run live provider tests and review failed tasks. Authorize a normal push as MarapellyRamu. Deploy through the participant's Vercel account. Verify public HTML, /health, /api/eval/token and /mcp with probe.py and a fresh browser. Update evidence with the actual URL and metrics. Keep the project accessible through the required date.

## Competition description (under 600 characters)

Twiggy Genie lets people find food in six cities, edit a cart and confirm simulated orders through chat or an MCP assistant. I used AI coding assistance to build a React interface, FastAPI commerce API, authenticated MCP tools and PostgreSQL transactions. The backend checks dietary restrictions, allergies, prices and consent before checkout. Next I would improve ambiguous substitutions and validate more conversations with a live model.
