# Twiggy Genie

Marapelly Ramu · AccioJob India AI Open 2026 · AI Engineer Build

Order simulated food in six Indian cities using Genie or a Streamable HTTP MCP client. Both use the same authenticated tools for menu discovery, cart edits, review, checkout, tracking and cancellation. There are no payments or real deliveries.

**Local build verified. Public release pending.** [Target repository](https://github.com/MarapellyRamu/Twiggy-Genie) is public. The local commits still need an authorized push. No verified Vercel URL or live Groq score exists yet. See [progress and test matrix](PROGRESS.md), [architecture](ARCHITECTURE.md), [walkthrough](INTERVIEW_PREP.md) and [AI disclosure](AI_USAGE.md).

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

Visit [the local app](http://127.0.0.1:8000). The API serves the compiled React/TypeScript, Tailwind and Vite frontend. Rebuild and restart after frontend edits. Python runtime dependencies are pinned separately in requirements.txt. The optional local Compose setup uses a named PostgreSQL 17 volume. Set a random URL-safe POSTGRES_PASSWORD in .env then run `docker compose up --build`. Compose configuration passed validation but the Docker engine was offline here.

### Dataset

[Official v1 ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) is fetched by app/seed.py if twiggy.zip is absent. Its SHA-256 must match the pinned archive before parsing. Keep the archive locally for offline runs. The importer verifies counts, relationships, required values and domains, strips descriptions and upserts IDs transactionally. Repeating the command preserves user data. SQLite uses twiggy.db locally.

The archive has 120 restaurants, 111 open, 3,000 dishes and 40 intents. There are 2,032 veg, 193 egg and 775 nonveg dishes. Spice includes zero despite the README range. D0013 is one example. Availability uses is_open as the simulation snapshot. Times are displayed for reference.

### Quick demo

Create your own test login with a unique synthetic email, password of at least eight characters, Bengaluru, a simulated address, vegetarian diet and peanut exclusion. Set a ₹10,000 cap to exercise large orders. Search for dosa, inspect a restaurant menu, add a dish and say “Make it two”. Review the total, delivery details and tool trace. Confirm and open Orders. Cancel within two minutes. A quantity with total above ₹2,000 requires two separate approvals. Sign out in Preferences and sign in again to inspect history.

The server reads the root .env. Enter your own key directly after `GROQ_API_KEY=` in that file and restart. Never put it in chat, client code, VITE variables or Git. GROQ_MODEL defaults to openai/gpt-oss-120b. [Groq documents tool use](https://console.groq.com/docs/model/openai/gpt-oss-120b) and [account limits](https://console.groq.com/docs/rate-limits). Model availability and reliability on the participant's account still need live verification. With no key the chat labels its limited rule-based mode **Basic search · AI offline**. Provider errors interrupt the turn. Check state before retrying.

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
python evaluate.py --mode live --limit 25 --pause 25
```

The main suite builds a temporary database, runs real migrations and opens fresh headless Edge contexts if web/dist exists. The PostgreSQL variant takes TWIGGY_TEST_URL for an **empty disposable test database only**. Run `python -m pytest tests/test_api.py tests/test_agent.py tests/test_audit.py -q`. Never point it at production. Test fixtures disable Groq. Browser tests require Edge or a compatible BROWSER_CHANNEL.

The live harness defaults to all 40. Each request gets a fresh identity. It checks SSE events, cart and order state against the archive, never model prose. It measures total case time including verification and excludes pauses. It counts emitted MCP tool results, sums reported prompt and completion tokens and estimates USD at $0.33 and $0.71 per million respectively, ignoring cache discounts for the default model. Update rates if changing models. No live report is written for a keyless server or zero recorded usage. Free-tier quotas may require multiple runs or pacing. See [Groq pricing](https://console.groq.com/docs/model/openai/gpt-oss-120b).

| Run | Cases passed | Detected constraint violations | Mean tools | Mean seconds | LLM usage |
|---|---:|---:|---:|---:|---|
| [Initial basic mode](artifacts/basic-initial.json) | 30/40 | 0 | 2.375 | 1.587 | None |
| [Updated basic mode](artifacts/basic.json) | 34/40 | 0 | 2.625 | 0.334 | None |
| Live Groq | 0 attempted | Unknown | Unknown | Unknown | Unverified |

Basic mode is a regression exercise, excluded from M6. It now parses quantities and prepares reviews. Case 5 conflicts with its ₹400 profile cap. Case 6 names a restaurant absent from the archive. Cases 15 and 29 returned no matching chicken biryani and cases 20 and 34 returned no qualifying dessert. The checker penalizes empty results on those tasks. It checks constrained behavior and selected dish details, not every nuance of recommendation quality. The 40 entries include repeated texts. These checks cannot cover every possible input.

## Production on Vercel

Use only the participant's authorized accounts. Do not reuse another person's sessions. No automatic cloud provisioning or deployment occurs in this repository.

1. In an owned free Neon project obtain the pooled runtime URL and the direct URL for the same empty database. Keep TLS options including sslmode=require or stronger. In local .env set DATABASE_URL to the pooled URL and DIRECT_DATABASE_URL to the direct URL, using postgresql:// or postgresql+psycopg://. Confirm ownership and target before running `alembic upgrade head` and `python -m app.seed`. Alembic uses the direct URL, seeding uses the runtime URL. Restore local SQLite settings after provisioning. See [Neon connection guidance](https://neon.com/docs/connect/connection-pooling).
2. After reviewing the secret scan and authorizing the GitHub identity MarapellyRamu, push main to the target repository without rewriting history. Import that repository in the participant's own Vercel account. Select FastAPI at repository root, Python 3.13, Node 24 and Fluid compute. vercel.json runs the web build into public for CDN delivery. Do not set a separate frontend root.
3. Set production server variables DATABASE_URL (pooled Neon), PRODUCTION=1, GROQ_API_KEY, GROQ_MODEL and PUBLIC_ORIGIN (the exact HTTPS production origin without a path). If omitted on Vercel, PUBLIC_ORIGIN uses VERCEL_PROJECT_PRODUCTION_URL. Do not upload .env or DIRECT_DATABASE_URL. Rebuild if the host changes. Keep production accessible without preview protection. Never disable protection for unrelated projects.
4. Verify the production origin in a fresh browser and run `python probe.py https://YOUR-PRODUCTION-HOST`. Check /health, /mcp, /api/eval/token, SSE first response, subsequent approvals, cancellation, and persistence after a cold start. The production URL is pending. Monitor quotas through 31 January 2027. The free tiers do not guarantee uptime.

[FastAPI on Vercel](https://vercel.com/docs/frameworks/backend/fastapi) and [MCP deployment](https://vercel.com/docs/mcp/build) describe the function model. Our duration is 90 seconds, within the documented 300-second Hobby Fluid compute ceiling. [Plan limits](https://vercel.com/docs/functions/limitations) still apply. Only the schema and local builds have been verified. Known limitations include an approximate ETA, one restaurant per cart, bounded history, basic-mode vocabulary, uncertain free-tier availability and no real delivery.

AI-assisted implementation and tests are disclosed in [AI_USAGE.md](AI_USAGE.md).
