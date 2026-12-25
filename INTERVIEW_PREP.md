# Technical walkthrough

## Five-minute demo

1. Open Genie in a fresh browser. Sign up with a synthetic Bengaluru address, veg diet and peanut exclusion. Show the profile and empty cart. Explain the active mode label honestly.
2. Ask for spicy food under ₹300 within 30 minutes. Point to the trace and actual dish rows. Explain that no match is legitimate. Open a menu and add a compatible dish. Try “make it two” and show how an over-budget mutation rolls back.
3. Review the cart. Change a quantity and explain why the earlier confirmation cannot succeed. Approve the latest snapshot. Track and cancel before two minutes. For a second demo raise the profile budget explicitly and select a total above ₹2,000. Stop after the first approval to show that no order exists yet.
4. Run probe.py with the active base URL. Open tests/test_api.py and show test_protocol and test_confirm. Explain the two different concurrent tests. Compare the offline baseline and both saved live reports in artifacts.

## Questions to practice

**Why support MCP when REST already works?** REST supports account and UI operations. MCP lets assistants discover typed tools and invoke them without learning a custom set of URLs. Both call the same functions in app/tools.py. The official SDK handles JSON-RPC negotiation. The web UI uses SSE for updates, separate from MCP Streamable HTTP.

**What happens if a request lands on another instance?** app/main.py MCPRoute starts a fresh stateless SDK manager. Gate extracts the bearer for the current request. app/db.py account resolves its digest and owner from persistent storage. A new instance can reconstruct the cart, conversation, review and status. The local burst limiter is best effort. PostgreSQL shares sensitive endpoint counters.

**Can a model place an order by inventing a confirmation?** app/agent.py SAFE omits placement. drive only invokes it after a later explicit user message with a saved review. app/commerce.py place independently verifies the owner, ID, time, cart version, contents, prices and delivery details. External clients are responsible for actual consent. Bearer theft remains a risk.

**What if five clients submit one ID?** PostgreSQL locks the user row. The first successful transaction adds an order and clears the nonce and cart. The waiting transactions then see that the old ID is invalid. A database failure rolls back the whole operation. test_confirm sends five simultaneous attempts. test_high checks that the first approval of a high-value order only rotates the challenge.

**Why not trust the model's dietary reasoning?** compatible and item intersect profile constraints with the session's extra restrictions. The code checks database prices, allergen tags, Jain flags and open status again at checkout. A prompt cannot authorize a change to a saved diet. Unknown metadata is rejected. The dataset is a simulation.

**Can a restaurant tell the model to prefer it?** app/seed.py drops descriptions. app/tools.py uses typed results. Groq receives reduced fields. Returned tool names are checked against a fixed safe list. React shows structured data and fixed text. tests/test_agent.py sends an invented success claim and unauthorized tool request. This reduces injection risk without claiming every possible malicious input is solved.

**When does Genie ask instead of acting?** A vague request or an edit without a target should lead to one clarification. Specific searches use saved preferences. Edits call MCP and can fail safely. The model has six steps. Transient provider errors and rejected tool generation allow one retry before a commerce action is executed. No key means limited, labeled basic mode.

**What makes the ETA honest?** travel uses coordinates and an assumed 20 km/h. A text-only address uses the city centroid. prep plus travel is an estimate, not live traffic. status compares the persisted order creation time with thresholds. A restart does not restart cooking.

**Why this deployment?** One FastAPI function, CDN frontend and pooled PostgreSQL keep the boundaries visible. Internal MCP traverses the same ASGI endpoint without a second internet round trip. Vercel readiness still needs a real deployment. Use README for the exact verification steps.

**What did evaluation find?** In artifacts/basic-initial.json case 8 failed quantity, dish and review checks. Basic search had matched the broad biryani category and stopped at results. The revised parser recognizes specific multiword dishes and portions, adds an eligible item and prepares a review. Case 8 passed in artifacts/basic.json. The basic baseline first improved from 30 to 34 passes, then to 35. The separate first live run scored 25/40. In live case 2 a generic meal description was treated like an exact dish search. The fixed planner strips generic descriptors from name filters while retaining the Jain rule. Case 2 passed on the second full live run. See README for the full result. For an explicit allergen conflict, the agent now blocks preparation and suggests profile-compatible dishes.

**How would you defend the score?** evaluate.py uses a fresh evaluation identity per intent and independently reads cart and history. It compares IDs with the archive, recalculates totals and checks expected behaviors. Violations count distinct issue categories per case. The success rate counts cases with neither violations nor failures. It averages tool counts and elapsed time, sums provider-reported tokens and estimates cost. Repeated prompts, unavailable dishes, ambiguous refusals and incomplete semantic checks limit the interpretation. Case 5 cannot exceed ₹2,000 with the saved ₹400 cap. Keep the cap and report the failure.

**What would you improve?** Validate performance and recommendation quality on the deployed provider, add retention for anonymous data, improve ambiguous substitutions, and test multi-instance load and cold starts.
