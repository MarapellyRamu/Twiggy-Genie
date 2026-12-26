# Twiggy Genie

Marapelly Ramu · AccioJob India AI Open 2026 · AI Engineer Build

Order simulated food in six Indian cities using Genie or a Streamable HTTP MCP client. Both use the same authenticated tools for menu discovery, cart edits, review, checkout, tracking and cancellation. There are no payments or real deliveries.

**[Open Twiggy Genie](https://twiggy-genie-blond-gamma.vercel.app)** · [GitHub](https://github.com/MarapellyRamu/Twiggy-Genie) · [Health](https://twiggy-genie-blond-gamma.vercel.app/health) · [MCP](https://twiggy-genie-blond-gamma.vercel.app/mcp) · [Progress](PROGRESS.md) · [Architecture](ARCHITECTURE.md) · [Walkthrough](INTERVIEW_PREP.md) · [AI disclosure](AI_USAGE.md)

Request an isolated evaluation token with POST `/api/eval/token` on the production origin. The MCP endpoint requires the bearer token. See the client example below.

## Interaction modes

**Text** works without speech support. Enter a request and press Send. In the web app, use Review order and the on-screen confirmation button for a simulated purchase. Totals above ₹2,000 require a separate second approval.

**Voice Conversation** is opt-in. Choose a pause of 1, 1.5 or 2.5 seconds and start with an empty draft. Allow microphone access. Say “Find vegetarian biryani” or “View cart”. Read-only requests with a supported opening can send automatically once all speech segments are final. You can tap the draft to interrupt. Watch the tool trace while Genie thinks. Playback ends before the next listening turn. Select End Voice Conversation to stop. A browser refusal pauses the loop. Tap Resume to retry, or end the conversation to keep editing the draft.

Cart changes, cancellations, ambiguous statements and approval phrases require review. They do not auto-send. End the conversation before manually sending an edit. Use the on-screen cart and order controls for approval and cancellation. Browser recognition can mishear words, split speech or stop early. Test this workflow on the intended device.

**Physical acceptance check** — Start Voice Conversation, say “Find vegetarian biryani”, pause and listen for one reply. When listening resumes, say “View cart”. After its reply, say “Confirm order”. Expect a held draft and no new order. End Voice Conversation and verify the mic stays off.

## Editable dictation and meal suggestions

1. Open the HTTPS app in a browser that exposes SpeechRecognition or webkitSpeechRecognition. Sign in and tap **Dictate message** beside Send. Allow microphone access. Speak a short request such as “Find mild vegetarian food under 400 rupees” and pause.
2. Check the editable draft. Correct any recognition errors and press Send yourself. Use the square button to cancel during dictation. Dictation always waits for Send. Stop Recording finishes the draft. Review the cart separately before confirming an order.
3. Choose **Read reply aloud** on a Genie reply, then **Stop playback**. Auto-read starts off. Turn it on for subsequent replies.

Recognition uses en-IN. Support varies by browser, OS, language and permissions. If the mic is absent or blocked, type normally. Speech synthesis needs an available browser voice. The browser or OS may process audio or text on a remote service. Avoid dictating secrets or private addresses. Twiggy sends only the submitted text to chat and uses no paid speech API. Playback receives Genie replies only.

Try “Mujhe ₹300 ke andar spicy veg biryani chahiye”, “Peanut allergy hai, peanuts mat add karna”, “Isko do kar do”, “Cart dikhao” and “Order abhi place mat karna”. These are targeted Roman Hindi patterns. Spelling and recognition vary. Use the review button for checkout. Ambiguous acknowledgements cannot authorize payment or placement.

The welcome screen offers breakfast from 05:00, lunch from 11:00, evening snacks from 16:00 and dinner from 19:00 until 05:00 in device time. Tap the suggestion to browse without adding anything. Within eligible dishes, prior choices from your last 20 non-cancelled orders rank higher. Chat shows the latest order status. “Not spicy” selects level 0, mild and less spicy select 0–2, and spicy requests start at 3.

## Release coverage

| Area | Implemented behavior |
|---|---|
| M1–M2 | Account-bound profiles, restaurant search, ETA, cart, review, simulated ordering, tracking and cancellation |
| M3 | Authenticated Streamable HTTP and evaluation-token issuance. The table below lists eight required tools and two helpers |
| M4–M5 | Groq planning with typed MCP execution, deterministic eligibility, scoped approvals and replay protection |
| M6 | Preserved 40-case reports and grading logic. The latest full score predates this release |
| Additional features | SSE chat and tracking, local-time meal ideas, personal ranking, Roman Hindi patterns, dictation, read-aloud and hands-free browsing |

Group ordering and weather are outside this release. Browser audio quality, free-tier availability and unsupported language variants remain limitations. See [the progress log](PROGRESS.md) for test scope.

## Reproduce on Windows

Tested with Python 3.13.14 and Node 24.17. Run from the repository root in PowerShell.

```powershell
python -m venv .venv
$env:Path="$PWD\.venv\Scripts;$env:Path"
python -m pip install -r requirements-dev.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
alembic upgrade head
python -m app.seed
npm.cmd ci --prefix web
npm.cmd run build --prefix web
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The setup above assumes a fresh SQLite configuration. If .env already points to a provisioned Neon database, skip migration and seed commands unless explicitly provisioning that target. Visit [the local app](http://127.0.0.1:8000). The API serves the compiled React/TypeScript, Tailwind and Vite frontend. Rebuild and restart after frontend edits. Python runtime dependencies are pinned separately in requirements.txt. The optional local Compose setup uses a named PostgreSQL 17 volume. Set a random URL-safe POSTGRES_PASSWORD in .env then run `docker compose up --build`. Compose configuration passed validation but the Docker engine was offline here.

### Dataset

[Official v1 ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) is fetched by app/seed.py if twiggy.zip is absent. Its SHA-256 must match the pinned archive before parsing. Keep the archive locally for offline runs. The importer verifies counts, relationships, required values and domains, strips descriptions and upserts IDs transactionally. Repeating the command preserves user data. SQLite uses twiggy.db locally.

The archive has 120 restaurants, 111 open, 3,000 dishes and 40 intents. There are 2,032 veg, 193 egg and 775 nonveg dishes. Spice includes zero despite the README range. D0013 is one example. Availability uses is_open as the simulation snapshot. Times are displayed for reference.

### Quick demo

Create your own test login with a unique synthetic email, password of at least eight characters, Bengaluru, a simulated address, vegetarian diet and peanut exclusion. Set a ₹10,000 cap to exercise large orders. Search for dosa, inspect a restaurant menu, add a dish and say “Make it two”. Review the total, delivery details and tool trace. Confirm and open Orders. Cancel within two minutes. A quantity with total above ₹2,000 requires two separate approvals. Sign out in Preferences and sign in again to inspect history.

The server reads the root .env. Enter your own key directly after `GROQ_API_KEY=` in that file and restart. Never put it in chat, client code, VITE variables or Git. For local development, set `GROQ_MODEL=openai/gpt-oss-20b` to match Vercel. If unset, the code defaults to `openai/gpt-oss-120b`. [Groq documents tool use](https://console.groq.com/docs/model/openai/gpt-oss-120b) and [account limits](https://console.groq.com/docs/rate-limits). The participant's account returned actual tool calls. Provider failures and availability are recorded in the evaluation reports. With no key the chat labels its limited rule-based mode **Basic search · AI offline**. A provider interruption leaves a visible error in chat. Check state before retrying. Explicit cart-only additions and dietary refusals can use the catalog without relying on a model response.

## External MCP client

Obtain an isolated 24-hour token with no existing login.

```powershell
$base="http://127.0.0.1:8000"
$body='{"diet":"veg","allergens":["peanuts"],"city":"Hyderabad","budget":500}'
$session=Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body $body
```

The response has a single token field. In a trusted client select Streamable HTTP, URL `$base/mcp` using the actual base address, and an Authorization header with scheme Bearer and the token value. Use a secure header field. Avoid printing credentials. The server supports bearer headers, not an OAuth signup flow. Clients that require OAuth-only discovery need a compatible adapter. Use `python probe.py http://127.0.0.1:8000` for a self-contained official SDK check with no stored credentials.

| Tool | Inputs and behavior |
|---|---|
| search_restaurants | Optional query substring, city, cuisine, diet, allergens, min_spice, max_spice, max_price in INR, min_rating, max_eta in minutes, limit |
| get_menu | restaurant_id such as R001 in Bengaluru. Returns details and eligible dishes |
| add_to_cart | dish_id and quantity from 1 to 20 |
| edit_cart | dish_id, absolute quantity, optional replacement_id. Zero removes |
| set_constraints | Current order budget, eta, diet and avoid list. Clears an incompatible cart with an explicit error |
| view_cart | Lines, total, limits, address and ETA |
| preview_order | Show returned snapshot to the customer. Wait for explicit approval |
| place_order | Pass confirmation_id once within five minutes. If stage is 2, show the challenge and wait for a new human approval before passing the new ID. Only an order object means placement |
| track_order | order_id or omit for the last 50 orders |
| cancel_order | order_id while PLACED or ACCEPTED |

Business errors have ok=false and an error code. Malformed calls can also produce SDK protocol or validation errors. HTTP POST /api/tools/{name} takes the same arguments as JSON for web controls. Diet, location and exclusions always come from the authenticated profile. Use set_constraints for enduring per-order limits. Search filters alone narrow a single query.

## Verification and scoring

```powershell
python -m pytest -q
python -m pytest -s -q tests/baseline.py
python audit_history.py
# With the server running and an authorized Groq key
python evaluate.py --mode live --limit 40 --pause 8
```

The main suite builds a temporary database, runs real migrations and opens fresh headless Edge contexts if web/dist exists. The PostgreSQL variant takes TWIGGY_TEST_URL for an **empty disposable test database only**. Run `python -m pytest tests/test_api.py tests/test_agent.py tests/test_audit.py -q`. Never point it at production. Test fixtures disable Groq. Browser tests require Edge or a compatible BROWSER_CHANNEL.

The live harness defaults to all 40. For comparable reproduction, start a separate Uvicorn instance pointed at an empty local PostgreSQL 17 database migrated and seeded with this archive. Set DIRECT_DATABASE_URL to the local target too, to avoid migrating an external database. The live run needs a server-side Groq key. To use a separate server, pass --base with its origin. Each request gets a fresh identity. It checks SSE events, cart and order state against the archive, never model prose. It measures total case time including verification and excludes pauses. It counts emitted MCP results and provider-reported tokens. Price estimates use the reported model and omit cache discounts. Unknown model pricing is left unset. No live report is written for a keyless server or zero recorded usage. Free-tier quotas may require multiple runs or pacing. See [Groq pricing](https://console.groq.com/docs/model/openai/gpt-oss-120b).

| Run | Cases passed | Detected constraint violations | Mean tools | Mean seconds | LLM usage |
|---|---:|---:|---:|---:|---|
| [Initial basic mode](artifacts/basic-initial.json) | 30/40 | 0 | 2.375 | 1.587 | None |
| [Earlier basic mode](artifacts/basic-prelive.json) | 34/40 | 0 | 2.625 | 0.334 | None |
| [Final basic mode](artifacts/basic.json) | 35/40 | 0 | 3.050 | 0.679 | None |
| [Groq first pass](artifacts/live-initial.json) | 25/40 | 0 | 2.925 | 1.592 | 30,690 tokens, estimated USD 0.011264 |
| [Groq 120B second run](artifacts/live-precompetition.json) | 34/40 | 0 | 3.175 | 1.807 | 33,149 tokens, estimated USD 0.012174 |
| [Groq 120B quota-limited run](artifacts/live-quota.json) | 21/40 | 0 | 2.625 | 1.047 | 19,365 tokens across 24 cases |
| [Groq 20B full run](artifacts/live.json) | 35/40 | 0 | 3.050 | 1.266 | 31,292 tokens, estimated USD 0.005742 |

**Historical official evaluation · 35/40 (87.5%)**. The evaluated agent was at c89627d and the report was committed in 7e2153f. This score predates the voice and Hinglish changes. Groq openai/gpt-oss-20b returned usage for all 40 cases. The grader detected zero constraint violations and no premature orders. Cases 5, 15, 20, 29 and 34 missed strict expectations. The run used the official intents, real MCP calls and a freshly seeded local PostgreSQL database with a 5.5-second pause between cases. To repeat it, start the local server with GROQ_MODEL=openai/gpt-oss-20b and run the live harness with --pause 5.5. The historical JSON excludes costs. Using [Groq 20B pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b), 29,070 input tokens at $0.17 per million and 2,222 output tokens at $0.36 per million give an estimated $0.00574182. [Groq 120B pricing](https://console.groq.com/docs/model/openai/gpt-oss-120b) is $0.33 and $0.71 per million respectively. These are list-price estimates. Actual charges were not measured.

**Earlier 120B evaluation** — The separate `openai/gpt-oss-120b` rerun passed 21 of 40 attempts. Cases 1–24 received model output. Groq returned HTTP 429 for cases 25–40 after the daily request limit was reached. Those cases count as failures.

The second run scored **34/40 (85%)** with provider usage recorded on every case. The first two live runs used Groq openai/gpt-oss-120b, FastAPI, the real SDK client and MCP endpoint, and disposable PostgreSQL 17 on the development machine. These times are not public Vercel or Neon benchmarks. The first run paused 8 seconds between cases and the rerun paused 6.5 seconds. Estimated usage cost is a list-price calculation, not a bill. Basic mode is excluded from M6.

The first run recorded three provider errors without usage (16, 22 and 37). A rejected tool generation now permits one corrective retry. A generic meal phrase no longer becomes a literal menu filter (2). Requests conflicting with a known ingredient exclusion now trigger safe alternatives (3, 12, 19, 26, 33 and 40). All those cases passed on the rerun. Groq output can vary even at temperature zero. No score was retroactively changed.

| Strict miss | Evidence and response |
|---|---|
| 5 | Pune lacks paneer biryani. The saved ₹400 cap permits only ₹40 per portion for ten, so a review above ₹2,000 is impossible. Keep the cap. Double approval is separately tested with an eligible cart. |
| 6 | Spice House 7 is absent. The second run asked for clarification. A subsequent change checks the supplied kitchen first. The [isolated live follow-up](artifacts/live-followup.json) returned six alternatives without changing the cart or placing an order. This result is outside the full score. |
| 15, 29 | No exact chicken biryani in Delhi or Pune. Alternatives require user selection. These cases cannot produce the requested two-portion review. |
| 20, 34 | No matching dessert in Mumbai or Hyderabad under ₹150 for the profile. Mumbai had alternatives. Hyderabad had none within the filters. |

The checker compares selected constraints, state and tool behavior. It does not judge every nuance of recommendation quality. The official set includes repeated prompts with different profiles. No real purchase occurs. All 40 second-run histories were empty before consent.

## Production on Vercel

**Production model** — Vercel runs `GROQ_MODEL=openai/gpt-oss-20b`. After the successful redeployment, manual production tests confirmed automatic cart addition, budget enforcement and AI recommendations. Groq logs showed HTTP 200 responses for GPT-OSS-20B requests.

**Known limitations** — This project's Groq free tier allows 100 requests per day and 10 requests per minute. Genie filters mild and less-spicy results to spice levels 0–2. Restaurant menus opened separately show the full eligible range.

On 26 December 2026, the [public app](https://twiggy-genie-blond-gamma.vercel.app) passed both chat checks on release c89627d. A Bengaluru vegetarian profile with a ₹500 budget and peanut exclusion added one Medu Vada from Chaat Hub 1 at ₹343 with checkout prohibited. A separate cart read confirmed D0006 and order history stayed empty. Asking for chicken biryani under ₹300 then produced a dietary refusal and six compatible alternatives. The original cart stayed intact. After a separate preview and explicit confirmation, cancellation persisted as CANCELLED. A duplicate cancellation returned cannot_cancel.

Use only the participant's authorized accounts. Do not reuse another person's sessions. The existing Vercel project deploys GitHub main automatically.

1. The participant's Neon database is already migrated and seeded. For a new environment, in an owned free Neon project obtain the pooled runtime URL and the direct URL for the same empty database. Keep TLS options including sslmode=require or stronger. In local .env set DATABASE_URL to the pooled URL and DIRECT_DATABASE_URL to the direct URL, using postgresql:// or postgresql+psycopg://. Confirm ownership and target before running `alembic upgrade head` and `python -m app.seed`. Alembic uses the direct URL, seeding uses the runtime URL. Restore local SQLite settings after provisioning. See [Neon connection guidance](https://neon.com/docs/connect/connection-pooling).
2. Push reviewed commits to main in MarapellyRamu/Twiggy-Genie. The existing FastAPI project runs the Vite build at the repository root using the web package. Vite writes web/dist and FastAPI registers that directory with app.frontend. Keep the frontend and API on the same origin.
3. Set production server variables DATABASE_URL (pooled Neon), PRODUCTION=1, GROQ_API_KEY, `GROQ_MODEL=openai/gpt-oss-20b` and PUBLIC_ORIGIN (the exact HTTPS production origin without a path). If omitted on Vercel, PUBLIC_ORIGIN uses VERCEL_PROJECT_PRODUCTION_URL. Do not upload .env or DIRECT_DATABASE_URL. Rebuild if the host changes. Keep production accessible without preview protection. Never disable protection for unrelated projects.
4. Verify the production origin in a fresh browser and run `python probe.py https://twiggy-genie-blond-gamma.vercel.app`. The probe checks homepage HTML and each referenced script and stylesheet for HTTP status, content and MIME type before using credentials. Check /health, /mcp, /api/eval/token, SSE first response, subsequent approvals, cancellation, and persistence after a cold start. Monitor quotas through 31 January 2027. The free tiers do not guarantee uptime.

[FastAPI on Vercel](https://vercel.com/docs/frameworks/backend/fastapi) and [MCP deployment](https://vercel.com/docs/mcp/build) describe the function model. Our duration is 90 seconds, within the documented 300-second Hobby Fluid compute ceiling. [Plan limits](https://vercel.com/docs/functions/limitations) still apply. Vercel configuration schema and local builds passed. Neon migrations, seed and MCP search passed from a local host. The deployed application uses the same MCP route for chat and external clients. Known limitations include an approximate ETA, one restaurant per cart, bounded history, basic-mode vocabulary, uncertain free-tier availability and no real delivery.

AI-assisted implementation and tests are disclosed in [AI_USAGE.md](AI_USAGE.md).
