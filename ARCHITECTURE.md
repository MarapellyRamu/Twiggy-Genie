# Architecture

## One deployment, two consumers

```mermaid
flowchart TD
  Browser[React app on Vercel] -->|same origin| HTTP[FastAPI Gate]
  Assistant[External MCP assistant] -->|Bearer /mcp| HTTP
  HTTP -->|/api/chat SSE| Genie[Genie orchestration]
  Genie -->|bounded tool planning| Groq
  Genie -->|SDK client over ASGITransport| HTTP
  HTTP -->|/mcp only| MCP[Stateless SDK manager]
  MCP --> Tools[Typed commerce tools]
  HTTP -->|/api/tools controls| Tools
  Tools --> Service[Commerce rules]
  Service --> DB[(Neon PostgreSQL)]
  HTTP -->|profile and auth| DB
```

The deployment target is Vercel. Local Uvicorn serves web/dist. The Vercel build writes web/dist and discovers app/main.py as a FastAPI function. There is no production SQLite path. Production database migration and ingestion run separately from serving traffic.

### Authentication and MCP

Signup validates a profile and hashes the password with Argon2id. Login verifies the hash. The public evaluation endpoint generates a user with no login password or email. It accepts only profile fields. Both flows issue a random 32-byte bearer value. Only its SHA-256 digest is indexed in tokens. Tokens expire after 24 hours and logout deletes the current token.

Gate authenticates every protected request before routing, including MCP initialization. A ContextVar carries the bearer through worker threads and resets in finally. An internal MCP request nested inside one authenticated chat can reuse the gate check only while the same bearer digest is active and unexpired. A different or missing token still needs independent authentication. Every commerce tool performs a fresh token-to-user join with an expiry check inside its transaction. The commerce transaction resolves the user from the token a second time. The client never chooses an owner. SQLAlchemy queries bind parameters, including order IDs, and scope order reads and writes to that owner.

The official client initializes, sends the initialized notification, requests tools/list and invokes tools/call. The SDK negotiates the protocol and serializes schemas and structured results. The JSON response option is part of Streamable HTTP. See [Python SDK](https://github.com/modelcontextprotocol/python-sdk) and [Vercel MCP guidance](https://vercel.com/docs/mcp/build).

The installed SDK allows one run context per session manager. MCPRoute creates a new stateless manager around the registered server for each request. No ASGI startup hook or sticky session is needed. Genie uses an official ClientSession with httpx.ASGITransport and the configured origin. It calls only /mcp, never /api/chat. The request still traverses Gate, SDK validation and the commerce transaction. It cannot send the bearer to a caller-supplied URL. External clients use ordinary HTTPS.

### Data and concurrency

* restaurants.id and dishes.id are the archive primary keys. dishes.restaurant_id is an indexed foreign key. JSON records preserve catalog fields without restaurant descriptions.
* users has a unique nullable email, password hash, profile, cart quantities by dish ID, current limits, version, one active review and up to eight chat summaries. The profile and cart share one row to serialize changes cheaply.
* tokens and orders reference users. Orders keep a random primary key, immutable purchase snapshot, creation timestamp and cancellation flag. Order reads recalculate progress.
* request_counts uses a hashed group, source and minute key with atomic PostgreSQL upsert. A local sliding window also limits bursts. Limits per minute are 20 for auth, 100 for evaluation, 60 for chat and 900 for other traffic locally. Shared proxy addresses can collide. Multiple clients can still exhaust provider quotas.

PostgreSQL uses its default READ COMMITTED isolation and SELECT FOR UPDATE on a user's row. SQLite development uses BEGIN IMMEDIATE for writers. All mutations use Session.begin. Exceptions roll back before a structured business error returns. Independent PostgreSQL users need not lock each other. No lock is held while waiting on a model or human.

### Confirmation sequence

```mermaid
sequenceDiagram
  participant H as Customer
  participant C as Genie or external client
  participant S as MCP and commerce
  participant D as Database
  C->>S: preview_order
  S->>D: Save snapshot, version, nonce and expiry
  S-->>C: Cart, amount, address, ETA and confirmation_id
  C-->>H: Display review
  H->>C: Approve
  C->>S: place_order with current ID
  S->>D: Lock owner and revalidate
  opt Total above INR 2000
    S->>D: Replace ID with stage 2, no order
    S-->>C: Second challenge
    C-->>H: Display amount and ask again
    H->>C: Approve again
    C->>S: place_order with replacement ID
    S->>D: Lock owner and revalidate again
  end
  S->>D: Insert order, clear review and cart, increment version, commit
  S-->>C: Order receipt
```

The nonce is random, valid for five minutes per stage and stored with the authenticated owner. A new review supersedes the old one. The chat action must also match the last Genie review. A review created in an outside MCP client cannot be submitted as a Genie action. Cart, profile or constraint edits invalidate the review. A fresh cart calculation must exactly equal the reviewed snapshot. Repeated submissions see either the second challenge or an empty review after the first commit. A lost response should trigger a history check. This provides duplicate rejection, not replay of a cached receipt.

Genie excludes place_order and cancel_order from model tools. It accepts only explicit confirmation text or a matching confirmation action after its own saved preview. The second stage requires “Confirm again”. Cancellation uses an order-specific action. Anyone with the bearer can use external tools directly. The external assistant must display the review and obtain genuine approval. The server can verify the challenge sequence but cannot observe a private conversation.

### Safety and agent decisions

agent.drive extracts common budget, ETA, diet and exclusion phrases. set_constraints combines exclusions and diets with the saved profile. The smaller budget wins. Incompatible carts are cleared with a visible error. Search filters can narrow the results further. Restaurant, dish, quantity, price and compatibility are checked on edits, preview and placement.

A vegetarian accepts veg only. Jain also requires jain_friendly. Eggetarian accepts veg and egg. Nonveg accepts all known categories. Egg allergy also blocks egg-category dishes. Unknown profile allergens fail validation. Unknown or missing dish tags fail closed. An empty official allergen list means no declared allergens. This simulation does not establish safety against real-world cross-contact.

Groq receives a restricted tool catalog and reduced context. Profile address, review keys, geographic coordinates and descriptions are excluded from structured model context. User-entered text is sent to the provider, so use synthetic details. The orchestrator handles one tool per step for up to six steps, a 15-second HTTP timeout, one bounded retry for a transient error or rejected tool generation and a 65-second overall deadline. The planner projects compact argument schemas from MCP discovery. Two planning fields, prepare and portions, guide server-side search, per-serving budget filtering and optional cart preparation. They are removed before invoking MCP. A failed exact lookup can broaden the dish or restaurant name for suggestions only. Alternative suggestions never trigger automatic substitution. The model can request clarification. A supplied restaurant gets checked before a generic question. A request for a milder swap uses the current kitchen menu, preserves quantity and checks spice and cost before edit_cart. Business text and cards are rendered from results and application templates. Model prose cannot claim placement. No generic code, SQL or network tools exist.

Price is an integer number of rupees in this archive. There are no extra charges. Travel uses a local equirectangular approximation of the coordinate difference in km multiplied by three minutes per km, rounded up. The destination is the profile coordinate pair or the average restaurant location in that city. Street text is never geocoded. ETA adds prep minutes, using the slowest dish in a single kitchen. Tracking advances at 30 seconds, 120 seconds, 70% of ETA and 100% of ETA through PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY and DELIVERED. Only the first two accept cancellation. CANCELLED is terminal.

### Operational limits

Use the Neon pooled URL for runtime and direct URL for Alembic. Remote connections require TLS settings. Each warm PostgreSQL engine keeps at most two idle connections with up to three extra in flight, checks liveness and recycles after 240 seconds. The runtime pool uses a separate SQLAlchemy session per operation. Alembic uses its own direct connection. Automatic prepared statements are disabled. Aggregate connection usage scales with instances. The Vercel function limit is configured for 90 seconds. Order SSE reconnects after four samples ten seconds apart. No timers or workers advance orders.

All API bodies are capped at 128 KiB including streamed requests. Same-origin browser access uses no permissive CORS policy. React escapes text, and Vercel headers restrict scripts and framing. Session storage can still be read by compromised first-party JavaScript. The server retains test users, expired tokens and order history until a future retention policy is implemented. Catalog scanning suits 3,000 dishes. Larger workloads need indexed relational filters, pagination, retention and provider quota management. Production latency, Vercel streaming and account permissions require live checks.

## Voice, language and recommendations

The React voice hook owns one recognizer session and one utterance. Cancellation drops late callbacks. Ordinary dictation writes an editable draft and requires Send. The browser handles microphone access and may use remote recognition or synthesis. Speech output takes application-authored messages, excluding the draft, profile, tool payloads, address and order snapshots. Neither speech API is required for text chat.

The server keeps the original text for explicit confirmation and uses a normalized copy for selected Roman Hindi phrases. The existing preview, expiry, replay and second-approval checks stay on the server. Search enforces the requested spice ceiling even on broader alternatives. A milder swap also filters menu candidates.

The device clock selects a meal shortcut. Its exact label triggers view_cart and search_restaurants, with the remaining budget and any existing restaurant restriction. Genie matches dish-name keywords among up to 100 eligible candidates and returns at most six. Stable sorting promotes matching IDs from the authenticated owner's 20 latest non-cancelled snapshots. No extra profile, LLM request or external service is needed. A valid choice can be absent from the first 100 results. The chat banner reads the latest order from the existing authenticated /api/events stream and can lag until the next update.

### Hands-free state machine

Idle → Listening → Processing speech → Thinking → Speaking → Listening. The opt-in conversation owns an abort controller. A session identity check discards late events. Each result reconstructs the cumulative transcript with a single replaceable interim tail. Silence calls stop to flush pending results. An unfinished lead-in gets more time. A four-second flush timeout, a 45-second recognition limit and a 30-second playback watchdog bound stalled operations.

Only a fully final, eligible transcript sends automatically. Recognition detaches before submission. A synchronous lock prevents duplicate requests. Playback finishes before a single restart. Held drafts accept edits and Send for eligible requests. Preview suspends recognition and playback until the user closes it and chooses Resume. End cancels the stream and releases timers and speech resources. The client never automatically retries a cart edit.

The server independently classifies each voice turn and permits reads plus at most one matching cart edit or a protected preview. Voice cannot place or cancel orders. The web approval controls use the existing confirmation protocol. MCP clients remain responsible for presenting approvals to users.

Each authenticated conversation retains its latest recommendation list in display order, deduplicated by dish ID. Read-only follow-ups preserve the list. The client supplies list and cart versions on relevant selections. Inside the locked cart transaction the server checks these identifiers, reapplies search constraints and validates the selected catalog entry. Stale or conflicting selections require clarification. A fresh cart read verifies successful edits.

### Result quality and deployment checks

A dietary qualifier narrows eligible dishes. Generic dish searches use food names, avoiding false matches from restaurant branding. Exact dish IDs and kitchen names still resolve before ranking. A cheaper or different fallback requires selection. The client suppresses repeated dish IDs within a turn. The tracking feed reconnects with a bounded failure count and compares order IDs and statuses before updating.

The public readiness probe parses HTML and verifies same-origin JS and CSS resources before requesting tokens. A JSON fallback for a stylesheet fails the probe even if HTTP status is 200. Browser smoke checks complement MIME checks because a valid content type alone cannot prove execution.
