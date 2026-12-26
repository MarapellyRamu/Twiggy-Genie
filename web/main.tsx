import { useState, useRef, useEffect, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { useVoice } from "./voice";
import {
  Mic,
  Square,
  Volume2,
  Sparkles,
  ShoppingBag,
  MapPin,
  ArrowUp,
  UserRound,
  History,
  X,
  Minus,
  Plus,
  Clock,
  Check,
  Trash2,
  ChevronRight,
  Flame,
  Leaf,
  Utensils,
} from "lucide-react";
import "./style.css";
type Data = Record<string, any>;
const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"],
  diets = ["veg", "jain", "eggetarian", "nonveg"],
  allergens = [
    "peanut",
    "tree_nut",
    "egg",
    "soy",
    "shellfish",
    "gluten",
    "dairy",
  ];
const labels = (s: string) => s.replaceAll("_", " ");
const logo = (
  <div className="brand">
    <span>
      <Sparkles size={23} />
    </span>
    Twiggy <em>Genie</em>
  </div>
);
function Bowl() {
  return (
    <svg viewBox="0 0 520 290" aria-hidden="true" className="bowl">
      <ellipse
        cx="257"
        cy="262"
        rx="184"
        ry="14"
        fill="#16291f"
        opacity=".28"
      />
      <g fill="#ffdb86">
        <path d="M74 39q4 34 30 35-26 3-30 34-4-30-31-34 27-3 31-35M438 114q2 21 23 23-21 3-23 24-3-21-24-24 21-2 24-23M324 18l4 13 13 4-13 4-4 13-4-13-13-4 13-4Z" />
      </g>
      <g stroke="#ffdb86" strokeWidth="8" strokeLinecap="round">
        <path d="M309 153L445 25M330 159L472 56" />
      </g>
      <path
        d="M121 166Q93 90 204 87Q279 22 362 100Q411 100 405 167Z"
        fill="#fff0cb"
      />
      {Array.from({ length: 18 }, (_, i) => (
        <ellipse
          key={i}
          cx={145 + i * 13}
          cy={122 + 19 * Math.sin(i * 12)}
          rx="5"
          ry="9"
          fill="#f0bf68"
          transform={"rotate(35 " + (145 + i * 13) + " 120)"}
        />
      ))}
      <g fill="#91c069" stroke="#264d37" strokeWidth="3">
        <path d="M177 166Q86 156 98 89Q151 77 177 166M175 153Q129 90 172 47Q218 76 175 153M174 155Q181 85 243 99Q236 169 174 155" />
      </g>
      <g fill="#e36031">
        <circle cx="339" cy="134" r="36" />
        <circle cx="387" cy="140" r="23" />
      </g>
      <ellipse cx="256" cy="139" rx="61" ry="49" fill="#fffaf0" />
      <circle cx="252" cy="139" r="31" fill="#ffc146" />
      <path
        d="M86 149H424Q410 232 312 253L309 264H203L200 253Q106 236 86 149"
        fill="#ff8355"
      />
      <path d="M89 161H422M125 214H386" stroke="#fff0cb" strokeWidth="8" />
      <path
        d="M118 176l21 21 21-21 21 21 21-21 21 21 21-21 21 21 21-21 21 21 21-21 21 21 21-21 14 14"
        stroke="#fff0cb"
        strokeWidth="6"
        fill="none"
      />
    </svg>
  );
}
async function request(path: string, body?: Data, method?: string) {
  const res = await fetch("/api/" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + (sessionStorage.token || ""),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401 && sessionStorage.token) {
    sessionStorage.removeItem("token");
    location.reload();
  }
  if (!res.ok) {
    const e = await res.json().catch(() => ({}));
    const reason = e.error || e.detail;
    throw Error(
      typeof reason === "string"
        ? labels(reason)
        : "Check your details and try again.",
    );
  }
  return res.json();
}
async function stream(
  path: string,
  fn: (x: any) => void,
  body?: Data,
  signal?: AbortSignal,
) {
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + sessionStorage.token,
    },
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  if (!res.ok || !res.body)
    throw Error("Stream unavailable. Try again shortly.");
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += value;
    const lines = buf.split("\n\n");
    buf = lines.pop()!;
    for (const line of lines)
      if (line.startsWith("data: ")) fn(JSON.parse(line.slice(6)));
  }
}
function Settings({ p = {} }: { p?: Data }) {
  return (
    <>
      <div className="grid grid-cols-2 gap-3">
        {[cities, diets].map((options, i) => (
          <label key={i}>
            {i ? "Diet" : "City"}
            <select
              name={i ? "diet" : "city"}
              defaultValue={i ? p.diet : p.city}
            >
              {options.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
        ))}
      </div>
      <label>
        Delivery address
        <input
          required
          name="address"
          minLength={2}
          maxLength={160}
          defaultValue={p.address}
          placeholder="House number, street, area"
        />
      </label>
      <label>
        Budget per order (₹)
        <input
          type="number"
          name="budget"
          min={1}
          max={100000}
          required
          defaultValue={p.budget || 500}
        />
      </label>
      <fieldset>
        <legend>Avoid allergens</legend>
        <div className="flex flex-wrap gap-2">
          {allergens.map((x) => (
            <label key={x} className="chip">
              <input
                type="checkbox"
                name="avoid"
                value={x}
                defaultChecked={p.allergens?.includes(x)}
              />
              {labels(x)}
            </label>
          ))}
        </div>
      </fieldset>
    </>
  );
}
function profile(f: FormData) {
  return {
    address: f.get("address"),
    budget: Number(f.get("budget")),
    city: f.get("city"),
    diet: f.get("diet"),
    allergens: f.getAll("avoid"),
  };
}
function Auth() {
  const [signup, set] = useState(false),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    wait(true);
    try {
      const data = await request(signup ? "signup" : "login", {
        email: f.get("email"),
        password: f.get("password"),
        ...(signup ? { profile: profile(f) } : {}),
      });
      sessionStorage.token = data.token;
      location.reload();
    } catch (err) {
      fail(String(err));
      wait(false);
    }
  }
  return (
    <main className="auth">
      <section>
        {logo}
        <div>
          <small>YOUR PERSONAL FOOD ASSISTANT</small>
          <h1>
            What are you
            <br />
            in the mood <i>for?</i>
          </h1>
          <p>
            Tell Genie what you crave. Find food that fits your diet, timing and
            budget across six cities.
          </p>
        </div>
        <Bowl />
      </section>
      <form onSubmit={submit}>
        <h2>{signup ? "Create your account" : "Welcome back"}</h2>
        <p>
          {signup
            ? "Set your preferences for safer recommendations."
            : "Sign in to start ordering with Genie."}
        </p>
        <label>
          Email
          <input
            type="email"
            name="email"
            placeholder="you@example.com"
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            placeholder="At least 8 characters"
            minLength={8}
            required
          />
        </label>
        {signup && <Settings />}
        <strong role="alert">{error}</strong>
        <button disabled={busy} className="primary">
          {signup ? "Create account" : "Sign in"}
          <ChevronRight />
        </button>
        <button
          type="button"
          onClick={() => {
            set(!signup);
            fail("");
          }}
        >
          {signup
            ? "Already registered? Sign in"
            : "New to Twiggy? Create account"}
        </button>
      </form>
    </main>
  );
}
function Lines({
  cart,
  edit,
}: {
  cart: Data;
  edit?: (id: string, n: number) => void;
}) {
  return (
    <>
      {cart.items.map((x: Data) => (
        <div key={x.id} className="line">
          <div>
            <b>{x.name}</b>
            <p>
              {x.quantity} × ₹{x.price}
            </p>
          </div>
          {edit ? (
            <div className="counter">
              <button
                aria-label="decrease"
                onClick={() => edit(x.id, x.quantity - 1)}
              >
                {x.quantity > 1 ? <Minus /> : <Trash2 />}
              </button>
              {x.quantity}
              <button
                aria-label="increase"
                onClick={() => edit(x.id, x.quantity + 1)}
              >
                <Plus />
              </button>
            </div>
          ) : (
            <b>₹{x.quantity * x.price}</b>
          )}
        </div>
      ))}
      <div className="line total">
        Total<b>₹{cart.total}</b>
      </div>
      <p>
        {cart.address}, {cart.city} · {cart.eta} min
      </p>
    </>
  );
}
function Home() {
  const hour = new Date().getHours();
  const meal =
    hour >= 5 && hour < 11
      ? "Breakfast"
      : hour >= 11 && hour < 16
        ? "Lunch"
        : hour >= 16 && hour < 19
          ? "Evening snack"
          : "Dinner";
  const [p, save] = useState<Data>({}),
    [cart, set] = useState<Data>({ items: [] }),
    [orders, history] = useState<Data[]>([]),
    [panel, open] = useState(""),
    [review, preview] = useState<Data>(),
    [busy, wait] = useState(false),
    [err, fail] = useState(""),
    [input, type] = useState(""),
    [chat, show] = useState<Data[]>([]),
    [mode, connect] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const voice = useVoice(type, (text, signal) =>
    ask(text, { voice: true }, signal),
  );
  const locked = useRef(false);
  const listId = useRef("");
  const reviewing =
    voice.active && ["Error", "Awaiting confirmation"].includes(voice.phase);
  useEffect(() => {
    if (panel && panel !== "review") voice.end();
  }, [panel]);
  const lastReply = chat.at(-1)?.message;
  useEffect(() => {
    if (!voice.active && voice.auto && lastReply)
      voice.speak(lastReply, chat.length - 1);
  }, [chat.length]);
  function append(x: Data) {
    show((c) => [...c, x]);
  }
  async function work(f: () => Promise<void>) {
    if (locked.current) return;
    locked.current = true;
    wait(true);
    fail("");
    try {
      await f();
    } catch (e) {
      if (!(e instanceof DOMException && e.name === "AbortError"))
        fail(
          e instanceof TypeError
            ? "Connection interrupted. Check your cart before retrying."
            : e instanceof Error
              ? e.message
              : "Unable to complete this request.",
        );
    } finally {
      locked.current = false;
      wait(false);
    }
  }
  async function tool(name: string, body: Data = {}) {
    const r = await request("tools/" + name, body);
    if (!r.ok) {
      const guidance: Record<string, string> = {
        budget_exceeded:
          "This change exceeds your budget. Try a smaller quantity.",
        one_restaurant_per_cart:
          "Choose a dish from the restaurant already in your cart.",
        diet_or_allergen_conflict:
          "This dish conflicts with your dietary or allergy settings.",
        cannot_cancel: "The cancellation window has closed.",
        empty_cart: "Add a dish before reviewing your order.",
      };
      throw Error(guidance[r.error] || labels(r.error || "Please try again."));
    }
    if (r.cart) set(r.cart);
    return r;
  }
  useEffect(() => {
    work(async () => {
      save(await request("profile"));
      await tool("view_cart");
    });
    const ac = new AbortController();
    async function follow() {
      let failures = 0;
      while (!ac.signal.aborted) {
        try {
          await stream(
            "events",
            (next) => {
              failures = 0;
              history((prev) =>
                prev.length === next.length &&
                prev.every(
                  (o, i) =>
                    o.order_id === next[i].order_id &&
                    o.status === next[i].status,
                )
                  ? prev
                  : next,
              );
            },
            undefined,
            ac.signal,
          );
        } catch (e) {
          if (ac.signal.aborted) return;
          if (++failures >= 3) throw e;
        }
        if (!ac.signal.aborted)
          await new Promise((resolve) => setTimeout(resolve, 1500));
      }
    }
    follow().catch(() => {
      if (!ac.signal.aborted)
        fail("Live tracking paused. Reopen Orders for updates.");
    });
    return () => ac.abort();
  }, []);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [chat]);
  async function ask(
    text: string,
    extra: Data = {},
    signal?: AbortSignal,
  ): Promise<string> {
    if (!text.trim() || locked.current || signal?.aborted) return "";
    if (
      !extra.confirmation_id &&
      /^(?:yes,? )?confirm(?: again| (?:the )?order)?[.! ]*$/i.test(text.trim())
    ) {
      fail("Open Review order and use the confirmation button.");
      return "";
    }
    if (!signal) voice.end();
    let reply = "";
    let interrupted = false;
    const seen = new Set<string>();
    const follows =
      /^(?:please )?(?:add|i want|remove|make|replace|swap|isko|(?:show|view|open)(?: me)?(?: the)? menu)\b/i.test(
        text.trim(),
      );
    type("");
    open("");
    preview(undefined);
    append({ user: text });
    await work(async () => {
      await stream(
        "chat",
        (x) => {
          if (signal?.aborted) return;
          if (x.mode) connect(x.mode);
          if (x.error) {
            interrupted = true;
            if (!x.message) fail(x.error);
          }
          if (x.message && reply !== x.message) {
            reply = x.message;
            append(x);
          }
          if (x.tool) {
            const r = x.result;
            if (x.list_id) listId.current = x.list_id;
            append({
              tool: x.tool,
              listId: x.list_id,
              ok: r.ok,
              dishes: r.dishes?.filter(
                (d: Data) => !seen.has(d.id) && seen.add(d.id),
              ),
              restaurants: r.restaurants,
            });
            if (r.cart) set(r.cart);
            if (r.confirmation_id) {
              voice.suspend();
              preview(r);
              open("review");
            }
            if (r.order) open("orders");
          }
        },
        {
          text,
          ...(follows
            ? { list_id: listId.current, cart_version: cart.version }
            : {}),
          ...extra,
        },
        signal,
      );
      if (signal) return;
      await tool("view_cart");
      history((await tool("track_order")).orders);
    });
    return interrupted ? "" : reply;
  }
  function edit(id: string, n: number) {
    work(async () => {
      await tool("edit_cart", { dish_id: id, quantity: n });
      preview(undefined);
    });
  }
  const bag = (
    <>
      <h3>
        <ShoppingBag />
        Your cart
      </h3>
      {cart.items.length ? (
        <>
          <p>{cart.items[0].restaurant}</p>
          <Lines cart={cart} edit={edit} />
          <button
            className="primary"
            disabled={busy}
            onClick={() => ask("Preview order")}
          >
            Review order <ChevronRight />
          </button>
        </>
      ) : (
        <div className="empty">
          <Utensils size={38} />
          <b>Your cart is empty</b>
          <p>Add a dish from Genie's suggestions to get started.</p>
        </div>
      )}
      <div className="note">
        <Leaf /> {p.diet} · ₹{cart.budget ?? p.budget} budget
        <br />
        {[...new Set([...(p.allergens || []), ...(cart.limits?.avoid || [])])]
          .map((x) => "No " + labels(x))
          .join(" · ")}
      </div>
    </>
  );
  return (
    <>
      <header>
        {logo}
        <span className="city">
          <MapPin />
          {p.city}
        </span>
        <nav>
          <button
            onClick={() => {
              open("orders");
              work(async () => history((await tool("track_order")).orders));
            }}
          >
            <History />
            Orders
          </button>
          <button aria-label="Profile" onClick={() => open("profile")}>
            <UserRound />
          </button>
          <button className="mobile" onClick={() => open("cart")}>
            <ShoppingBag />
            {cart.items.length > 0 ? "₹" + cart.total : "0"}
          </button>
        </nav>
      </header>
      <main className="home">
        <section className="talk">
          {orders[0] && (
            <div className="tracking" role="status">
              <Clock size={16} /> Latest order ·{" "}
              {labels(orders[0].status).toLowerCase()}
            </div>
          )}
          <article>
            {!chat.length && (
              <div className="hello">
                <div className="star">
                  <Sparkles size={32} />
                </div>
                <h2>What sounds good?</h2>
                <p>Give me a craving, a budget or a delivery time.</p>
                <div className="suggest">
                  {[
                    meal + " ideas",
                    "Spicy under ₹300",
                    "Ready in 30 minutes",
                    "Find me a dosa",
                    "Dessert under ₹200",
                  ].map((x, i) => (
                    <button
                      key={x}
                      disabled={busy || voice.active || voice.listening}
                      onClick={() => ask(x)}
                    >
                      {i === 1 ? <Flame /> : i === 2 ? <Clock /> : <Utensils />}
                      {x}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {chat.map((x, i) => (
              <div key={i}>
                {x.user ? (
                  <div className="mine">{x.user}</div>
                ) : x.message ? (
                  <div className="reply">
                    <Sparkles />
                    {x.message}
                    {voice.supported && (
                      <button
                        className="audio"
                        disabled={voice.active || voice.listening}
                        aria-label={
                          voice.reading === i
                            ? "Stop playback"
                            : "Read reply aloud"
                        }
                        onClick={() => voice.speak(x.message, i)}
                      >
                        {voice.reading === i ? <Square /> : <Volume2 />}
                      </button>
                    )}
                  </div>
                ) : (
                  <small className="trace">
                    {x.ok ? <Check /> : <X />}
                    {labels(x.tool)}
                    {x.dishes?.length
                      ? " · " + x.dishes.length + " matches"
                      : ""}
                  </small>
                )}
                {x.tool === "search_restaurants" &&
                  x.restaurants?.length > 0 && (
                    <div className="kitchens">
                      {x.restaurants.map((r: Data) => (
                        <button
                          key={r.id}
                          disabled={busy}
                          onClick={() =>
                            ask("View menu " + r.id, { list_id: x.listId })
                          }
                        >
                          <b>
                            {r.name} · ★ {r.rating}
                          </b>
                          <small>
                            {r.cuisine} · {r.open_hours}
                          </small>
                          <span>View menu →</span>
                        </button>
                      ))}
                    </div>
                  )}
                {x.dishes?.length > 0 && (
                  <div className="cards">
                    {x.dishes.map((d: Data) => (
                      <div className="dish" key={d.id} data-dish-id={d.id}>
                        <small>
                          {d.restaurant} · ★{" "}
                          {
                            x.restaurants?.find(
                              (r: Data) => r.id === d.restaurant_id,
                            )?.rating
                          }
                        </small>
                        <b>{d.name}</b>
                        <p>
                          {d.veg_type} {d.jain_friendly && "· Jain"} · Spice{" "}
                          {d.spice_level}/5 · {d.eta} min
                        </p>
                        <p>
                          {d.allergens.length
                            ? "Contains " + d.allergens.map(labels).join(", ")
                            : "No listed allergens"}
                        </p>
                        <div className="flex items-center justify-between mt-auto">
                          <b>₹{d.price}</b>
                          <button
                            disabled={busy}
                            onClick={() =>
                              ask("Add " + d.id, { list_id: x.listId })
                            }
                          >
                            <Plus />
                            Add
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {busy && <p role="status">Checking with Twiggy…</p>}
            <div ref={end} />
          </article>
          <footer>
            {voice.supported && voice.canListen && (
              <div className={"conversation" + (voice.active ? " active" : "")}>
                {voice.active ? (
                  <>
                    <strong role="status">{voice.phase}</strong>
                    {reviewing && (
                      <button disabled={busy} onClick={voice.resume}>
                        Resume
                      </button>
                    )}
                    <button onClick={voice.end}>End Voice Conversation</button>
                  </>
                ) : (
                  <>
                    <button
                      disabled={busy || voice.listening || !!input.trim()}
                      onClick={voice.begin}
                    >
                      <Mic size={16} /> Voice Conversation
                    </button>
                    <label>
                      Pause{" "}
                      <select
                        aria-label="Speech pause"
                        value={voice.pause}
                        onChange={(e) => voice.setPause(Number(e.target.value))}
                      >
                        <option value={1000}>1 s</option>
                        <option value={1500}>1.5 s</option>
                        <option value={2500}>2.5 s</option>
                      </select>
                    </label>
                  </>
                )}
              </div>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (busy || voice.listening) return;
                if (reviewing) voice.review(input);
                else if (!voice.active) ask(input);
              }}
            >
              <input
                aria-label="Message Genie"
                readOnly={
                  voice.listening ||
                  (voice.active &&
                    !["Error", "Awaiting confirmation"].includes(voice.phase))
                }
                onFocus={() => {
                  if (voice.active && voice.listening) voice.end();
                }}
                placeholder="Ask Genie for a dish or edit your cart…"
                value={input}
                onChange={(e) => type(e.target.value)}
                maxLength={500}
              />
              {voice.canListen && !voice.active && (
                <button
                  type="button"
                  className="audio"
                  disabled={busy}
                  aria-label={
                    voice.listening ? "Cancel dictation" : "Dictate message"
                  }
                  onClick={() => voice.listen(input)}
                >
                  {voice.listening ? <Square /> : <Mic />}
                </button>
              )}
              <button
                disabled={
                  busy ||
                  (voice.active && !reviewing) ||
                  voice.listening ||
                  !input.trim()
                }
                aria-label="Send"
              >
                <ArrowUp />
              </button>
            </form>
            <p role="status">
              {voice.status ||
                (mode || "Twiggy Genie") + " · Simulated delivery"}
            </p>
            {voice.supported && !voice.active && (
              <label className="auto">
                <input
                  type="checkbox"
                  checked={voice.auto}
                  onChange={(e) => {
                    voice.setAuto(e.target.checked);
                    if (!e.target.checked) voice.stop();
                  }}
                />{" "}
                Auto-read replies
              </label>
            )}
          </footer>
        </section>
        <aside>{bag}</aside>
      </main>
      {panel && (
        <div className="shade">
          <section className="modal" role="dialog" aria-modal="true">
            <button
              className="close"
              aria-label="Close"
              onClick={() => {
                open("");
                preview(undefined);
              }}
            >
              <X />
            </button>
            {panel === "cart" ? (
              bag
            ) : panel === "profile" ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  work(async () => {
                    save(await request("profile", profile(f), "PUT"));
                    await tool("view_cart");
                    show([]);
                    listId.current = "";
                    open("");
                  });
                }}
              >
                <h3>Preferences</h3>
                <Settings p={p} />
                <p>
                  Saving resets chat filters and pending reviews. Remove
                  incompatible items first.
                </p>
                <button className="primary" disabled={busy}>
                  Save preferences
                </button>
                <button
                  type="button"
                  onClick={() =>
                    work(async () => {
                      await request("logout", {});
                      sessionStorage.removeItem("token");
                      location.reload();
                    })
                  }
                >
                  Sign out
                </button>
              </form>
            ) : panel === "review" && review ? (
              <>
                <h3>{review.stage === 2 ? "Confirm again" : "Review order"}</h3>
                <Lines cart={review.cart} />
                {review.high_value && (
                  <p>Orders over ₹2,000 require two approvals.</p>
                )}
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() =>
                    ask(
                      review.stage === 2 ? "Confirm again" : "Confirm order",
                      { confirmation_id: review.confirmation_id },
                    )
                  }
                >
                  {review.stage === 2 ? "Confirm again" : "Confirm order"} · ₹
                  {review.cart.total}
                </button>
              </>
            ) : (
              <>
                <h3>Orders</h3>
                {!orders.length && <p>No orders yet.</p>}
                {orders.map((o) => (
                  <div key={o.order_id} className="receipt">
                    <small>{new Date(o.created * 1000).toLocaleString()}</small>
                    <Lines cart={o.cart} />
                    {o.status === "CANCELLED" ? (
                      <b>Cancelled</b>
                    ) : (
                      <ol>
                        {[
                          "PLACED",
                          "ACCEPTED",
                          "PREPARING",
                          "OUT_FOR_DELIVERY",
                          "DELIVERED",
                        ].map((s) => (
                          <li
                            key={s}
                            className={o.status === s ? "current" : ""}
                          >
                            {labels(s)}
                          </li>
                        ))}
                      </ol>
                    )}
                    {["PLACED", "ACCEPTED"].includes(o.status) && (
                      <button
                        onClick={() =>
                          ask("Cancel order", { cancel_id: o.order_id })
                        }
                      >
                        Cancel order
                      </button>
                    )}
                  </div>
                ))}
              </>
            )}
          </section>
        </div>
      )}
      {err && (
        <button role="alert" className="error" onClick={() => fail("")}>
          {err}
          <X />
        </button>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  sessionStorage.token ? <Home /> : <Auth />,
);
