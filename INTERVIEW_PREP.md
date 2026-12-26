# Technical walkthrough

## Production evidence

**Which model runs in production?** Vercel uses `GROQ_MODEL=openai/gpt-oss-20b`. After redeployment, manual tests confirmed automatic cart addition, budget enforcement and AI recommendations. Groq logs showed HTTP 200 responses for GPT-OSS-20B requests. The logs confirm model use independently of the cart checks.

**What can affect the demo?** The project's Groq free tier allows 100 requests per day and 10 requests per minute. Genie filters mild and less-spicy results to spice levels 0–2. Restaurant menus opened separately show the full eligible range. Check the displayed spice level before choosing a dish.

On 26 December 2026, the [public app](https://twiggy-genie-blond-gamma.vercel.app) passed both chat checks on release c89627d. A Bengaluru vegetarian profile with a ₹500 budget and peanut exclusion added one Medu Vada from Chaat Hub 1 at ₹343 with checkout prohibited. A separate cart read confirmed D0006 and order history stayed empty. Asking for chicken biryani under ₹300 then produced a dietary refusal and six compatible alternatives. The original cart stayed intact. After a separate preview and explicit confirmation, cancellation persisted as CANCELLED. A duplicate cancellation returned cannot_cancel.

**How did the fix protect the cart?** The agent checks the saved and active diet before applying limits that could clear an existing cart. A conflicting request uses read-only MCP search. A cart-only instruction resolves the requested item and checks persistence through view_cart. Only an explicit follow-up confirmation can place an order. An empty plan prompts clarification, and an interrupted stream returns a safe error.

**Historical official evaluation · 35/40 (87.5%)**. The evaluated agent was at c89627d and the report was committed in 7e2153f. This score predates the voice and Hinglish changes. Groq openai/gpt-oss-20b returned usage for all 40 cases. The grader detected zero constraint violations and no premature orders. Cases 5, 15, 20, 29 and 34 missed strict expectations. The run used the official intents, real MCP calls and a freshly seeded local PostgreSQL database with a 5.5-second pause between cases. To repeat it, start the local server with GROQ_MODEL=openai/gpt-oss-20b and run the live harness with --pause 5.5. The 20B report omits the harness's 120B price estimates.

**Earlier 120B evaluation** — The separate `openai/gpt-oss-120b` rerun passed 21 of 40 attempts. Cases 1–24 received model output. Groq returned HTTP 429 for cases 25–40 after the daily request limit was reached. Those cases count as failures.

Use the [per-case report](artifacts/live.json) to explain the five misses. Case 6 now offers alternatives for an unavailable restaurant. The production checks and local evaluation measure different things.

## Voice demo and safety checks

Start with the device-time meal chip and show the empty cart. Dictate “Cart dikhao”, edit the draft and send it. Play the reply and stop it. Try “Isko do kar do” with one item and show budget enforcement. Say “Order abhi place mat karna” and check history. Use the explicit review controls for a simulated order. The newest status appears inside chat.

Explain why recognition needs review, why the browser may send audio to its own service and why Roman Hindi patterns cannot guarantee transcription quality. A missing microphone button means the browser did not expose recognition. Use typed input for the demo in that case. Show how a past selection can move up among already eligible meal ideas. Cancelled orders and other accounts do not contribute.

The two targeted live spice checks both returned six dishes rated 0–2. The earlier 40-case score remains historical. Mocked browser tests do not establish physical microphone or speaker performance.

## Five-minute demo

1. Open Genie in a fresh browser. Sign up with a synthetic Bengaluru address, veg diet and peanut exclusion. Show the profile and empty cart. Explain the active mode label honestly.
2. Ask for spicy food under ₹300 within 30 minutes. Point to the trace and actual dish rows. Explain that no match is legitimate. Open a menu and add a compatible dish. Try “make it two” and show how an over-budget mutation rolls back.
3. Review the cart. Change a quantity and explain why the earlier confirmation cannot succeed. Approve the latest snapshot. Track and cancel before two minutes. For a second demo raise the profile budget explicitly and select a total above ₹2,000. Stop after the first approval to show that no order exists yet.
4. Run probe.py with the active base URL. Open tests/test_api.py and show test_protocol and test_confirm. Explain the two different concurrent tests. Compare the offline baseline and the saved live reports in artifacts.

## Questions to practice

**Why support MCP when REST already works?** REST supports account and UI operations. MCP lets assistants discover typed tools and invoke them without learning a custom set of URLs. Both call the same functions in app/tools.py. The official SDK handles JSON-RPC negotiation. The web UI uses SSE for updates, separate from MCP Streamable HTTP.

**What happens if a request lands on another instance?** app/main.py MCPRoute starts a fresh stateless SDK manager. Gate extracts the bearer for the current request. app/db.py account resolves its digest and owner from persistent storage. A new instance can reconstruct the cart, conversation, review and status. The local burst limiter is best effort. PostgreSQL shares sensitive endpoint counters.

**Can a model place an order by inventing a confirmation?** app/agent.py SAFE omits placement. drive only invokes it after a later explicit user message with a saved review. app/commerce.py place independently verifies the owner, ID, time, cart version, contents, prices and delivery details. External clients are responsible for actual consent. Bearer theft remains a risk.

**What if five clients submit one ID?** PostgreSQL locks the user row. The first successful transaction adds an order and clears the nonce and cart. The waiting transactions then see that the old ID is invalid. A database failure rolls back the whole operation. test_confirm sends five simultaneous attempts. test_high checks that the first approval of a high-value order only rotates the challenge.

**Why not trust the model's dietary reasoning?** compatible and item intersect profile constraints with the session's extra restrictions. The code checks database prices, allergen tags, Jain flags and open status again at checkout. A prompt cannot authorize a change to a saved diet. Unknown metadata is rejected. The dataset is a simulation.

**Can a restaurant tell the model to prefer it?** app/seed.py drops descriptions. app/tools.py uses typed results. Groq receives reduced fields. Returned tool names are checked against a fixed safe list. React shows structured data and fixed text. tests/test_agent.py sends an invented success claim and unauthorized tool request. This reduces injection risk without claiming every possible malicious input is solved.

**When does Genie ask instead of acting?** A vague request or an edit without a target should lead to one clarification. Specific searches use saved preferences. Edits call MCP and can fail safely. The model has six steps. Transient provider errors and rejected tool generation allow one retry before a commerce action is executed. No key means limited, labeled basic mode.

**What makes the ETA honest?** travel uses coordinates and an assumed 20 km/h. A text-only address uses the city centroid. prep plus travel is an estimate, not live traffic. status compares the persisted order creation time with thresholds. A restart does not restart cooking.

**Why this deployment?** One FastAPI function, a Vite frontend in web/dist and pooled PostgreSQL keep the boundaries visible. Internal MCP traverses the same ASGI endpoint without a second internet round trip. The [public deployment](https://twiggy-genie-blond-gamma.vercel.app) serves the app, /health, /api/eval/token and /mcp. Use probe.py for a fresh SDK check.

**What did evaluation find?** In artifacts/basic-initial.json case 8 failed quantity, dish and review checks. Basic search had matched the broad biryani category and stopped at results. The revised parser recognizes specific multiword dishes and portions, adds an eligible item and prepares a review. Case 8 passed in artifacts/basic.json. The basic baseline first improved from 30 to 34 passes, then to 35. The separate first live run scored 25/40. In live case 2 a generic meal description was treated like an exact dish search. The fixed planner strips generic descriptors from name filters while retaining the Jain rule. Case 2 passed on the second full live run. See README for the full result. For an explicit allergen conflict, the agent now blocks preparation and suggests profile-compatible dishes.

**How would you defend the score?** evaluate.py uses a fresh evaluation identity per intent and independently reads cart and history. It compares IDs with the archive, recalculates totals and checks expected behaviors. Violations count distinct issue categories per case. The success rate counts cases with neither violations nor failures. It averages tool counts and elapsed time, sums provider-reported tokens and estimates cost. Repeated prompts, unavailable dishes, ambiguous refusals and incomplete semantic checks limit the interpretation. Case 5 cannot exceed ₹2,000 with the saved ₹400 cap. Keep the cap and report the failure.

**What would you improve?** Validate performance and recommendation quality on the deployed provider, add retention for anonymous data, improve ambiguous substitutions, and test multi-instance load and cold starts.

## Hands-free release walkthrough

Choose Voice Conversation with an empty draft and say “Find vegetarian biryani”. In Hyderabad the catalog has Veg Dum Biryani. In Bengaluru a restaurant name containing Biryani previously produced dessert matches. The fix separates vegetarian filtering from the food name and offers alternatives explicitly when needed.

Explain Listening, Processing speech, Thinking and Speaking. Recognition pauses before playback and restarts once after playback. A failed restart enters Error with a Resume button. “Confirm order” enters Awaiting confirmation without a request. End the session, review the cart and use the confirmation button. An expired, reused, cross-user or stale review fails in code even if the model claims success.

Group coordination and weather lookup would add shared ownership or external-service failure modes. They were omitted to protect the existing ordering path and zero-cost deployment. Demonstrate the probe's asset MIME check and describe the free-tier limits. The historical 20B estimate is about $0.005742 for 40 cases at uncached list prices. The current release has targeted checks only.
