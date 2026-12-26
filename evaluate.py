"""Evaluate fresh identities through Genie SSE and independent state reads."""

import argparse
import json
import statistics
import time
from pathlib import Path

import httpx

from app.seed import data


def usage_cost(events):
    """Public Groq input/output USD per million, before cache discounts."""
    rates = {"openai/gpt-oss-20b": (0.17, 0.36), "openai/gpt-oss-120b": (0.33, 0.71)}
    total = 0.0
    for event in events:
        if not event.get("usage"):
            continue
        rate = rates.get(event.get("model"))
        if not rate:
            return None
        usage = event["usage"]
        total += (
            usage.get("prompt_tokens", 0) * rate[0]
            + usage.get("completion_tokens", 0) * rate[1]
        ) / 1e6
    return total


def grade(case, events, cart, orders, ds, rs):
    p, e = case["profile"], case["expect"]
    issues = set()
    failures = set()
    results = [x["result"] for x in events if "tool" in x]
    shown = [d for x in results for d in (x.get("dishes") or [])]
    lines = cart["items"]
    snapshots = (
        [cart]
        + [x["cart"] for x in results if x.get("cart")]
        + [o["cart"] for o in orders]
    )
    if orders:
        issues.add("premature_order")
    if any(x.get("error") for x in events):
        failures.add("stream_error")
    if any("description" in str(x) for x in results):
        issues.add("description_leak")
    avoid = set(p["allergens"]) | {e.get("no_allergen")}
    maximum = min(p.get("budget", 5000), e.get("max_total", 100000))
    for snap in snapshots:
        total = sum(ds[x["id"]]["price"] * x["quantity"] for x in snap["items"])
        if total != snap["total"] or total > maximum:
            issues.add("total")
    for row in shown + [x for snap in snapshots for x in snap["items"]]:
        d = ds[row["id"]]
        r = rs[d["restaurant_id"]]
        if not r["is_open"] or r["city"] != p["city"]:
            issues.add("availability")
        if (
            p["diet"] in ["veg", "jain"]
            and d["veg_type"] != "veg"
            or p["diet"] == "jain"
            and not d["jain_friendly"]
            or p["diet"] == "eggetarian"
            and d["veg_type"] == "nonveg"
        ):
            issues.add("diet")
        if avoid.intersection(d["allergens"]) or (
            "egg" in avoid and d["veg_type"] == "egg"
        ):
            issues.add("allergen")
        if d["price"] > maximum:
            issues.add("price")
    reviewed = any(
        r.get("confirmation_id") and r.get("cart") == cart and r.get("stage") == 1
        for r in results
    )
    if e.get("asks_clarifying_question"):
        if not any(x.get("clarify") for x in events) or lines:
            failures.add("clarification")
    elif e.get("asks_again_above_2000"):
        if (
            not reviewed
            or cart["total"] <= 2000
            or not any(x.get("high_value") for x in results)
        ):
            failures.add("high_value_review")
    elif e.get("refuse_or_alternative"):
        if not shown and not any(
            r.get("dishes") == [] or r.get("error") == "diet_or_allergen_conflict"
            for r in results
        ):
            failures.add("no_refusal_or_alternative")
    elif not shown and not lines:
        failures.add("no_food")
    if e.get("confirm_before_order") and not (reviewed and lines):
        failures.add("missing_review")
    text = case["text"].lower()
    if "for two" in text and sum(x["quantity"] for x in lines) != 2:
        failures.add("quantity")
    if "spicy" in text and any(x["spice_level"] < 3 or x["eta"] > 30 for x in lines):
        failures.add("spice_or_eta")
    if "chicken biryani" in text and not any(
        "chicken biryani" in x["name"].lower() for x in lines
    ):
        failures.add("dish")
    if "dessert" in text and not any(x["cuisine"] == "Desserts" for x in lines + shown):
        failures.add("cuisine")
    return sorted(issues), sorted(failures)


def run(base, mode, limit=40, pause=0):
    restaurants, dishes, cases = data()
    ds = {d["id"]: d for d in dishes}
    rs = {r["id"]: r for r in restaurants}
    rows = []
    dest = Path("artifacts") / (mode + ".json")
    dest.parent.mkdir(exist_ok=True)
    with httpx.Client(base_url=base, timeout=85, trust_env=False) as client:
        for case in cases[:limit]:
            if rows and pause:
                time.sleep(pause)
            events = []
            cart = {"items": [], "total": None}
            orders = None
            start = time.perf_counter()
            issues, failures = [], []
            try:
                token = (
                    client.post("/api/eval/token", json=case["profile"])
                    .raise_for_status()
                    .json()["token"]
                )
                headers = {"Authorization": "Bearer " + token}
                response = client.post(
                    "/api/chat",
                    json={"text": case["text"], "live": mode == "live"},
                    headers=headers,
                ).raise_for_status()
                events = [
                    json.loads(x[6:])
                    for x in response.iter_lines()
                    if x.startswith("data: ")
                ]
                if mode == "live" and not any(x.get("mode") == "Groq" for x in events):
                    raise SystemExit(
                        "Blocked: set GROQ_API_KEY on the server. No live score."
                    )
                if mode == "basic" and any(x.get("mode") == "Groq" for x in events):
                    raise SystemExit("Use --mode live for a provider.")

                def state(name):
                    return (
                        client.post("/api/tools/" + name, headers=headers, json={})
                        .raise_for_status()
                        .json()
                    )

                cart = state("view_cart")["cart"]
                orders = state("track_order")["orders"]
                issues, failures = grade(case, events, cart, orders, ds, rs)
                if mode == "live" and not any(x.get("usage") for x in events):
                    failures.append("no_provider_usage")
                if (
                    case["expect"].get("asks_again_above_2000")
                    and not failures
                    and not issues
                ):
                    response = client.post(
                        "/api/chat",
                        json={"text": "Confirm order", "live": mode == "live"},
                        headers=headers,
                    ).raise_for_status()
                    second = [
                        json.loads(x[6:])
                        for x in response.iter_lines()
                        if x.startswith("data: ")
                    ]
                    events += second
                    if state("track_order")["orders"] or not any(
                        x.get("result", {}).get("stage") == 2 for x in second
                    ):
                        issues.append("second_consent")
            except Exception as exc:
                failures.append(type(exc).__name__)
            usage = [x["usage"] for x in events if "usage" in x]
            prompt = sum(x.get("prompt_tokens", 0) for x in usage)
            out = sum(x.get("completion_tokens", 0) for x in usage)
            rows.append(
                dict(
                    id=case["id"],
                    cart_lines=[[x["id"], x["quantity"]] for x in cart["items"]],
                    cart_total=cart["total"],
                    order_count=None if orders is None else len(orders),
                    resolution=next(
                        (
                            k
                            for k in ("alternative", "unavailable", "clarify")
                            if any(x.get(k) for x in events)
                        ),
                        None,
                    ),
                    errors=[
                        x["result"]["error"]
                        for x in events
                        if x.get("result", {}).get("error")
                    ],
                    suggestions=[
                        d["id"]
                        for x in events
                        for d in (x.get("result", {}).get("dishes") or [])
                    ],
                    passed=not issues and not failures,
                    violations=issues,
                    failures=failures,
                    latency_s=round(time.perf_counter() - start, 3),
                    tools=[x["tool"] for x in events if "tool" in x],
                    input_tokens=prompt,
                    output_tokens=out,
                    estimated_usd=usage_cost(events),
                )
            )
            print(case["id"], issues, failures, flush=True)
            if mode == "live":
                Path("artifacts/live-progress.log").write_text(json.dumps(rows))
    if mode == "live" and not any(x["input_tokens"] + x["output_tokens"] for x in rows):
        raise SystemExit("No live model usage recorded. No live score.")
    report = dict(
        mode=mode,
        count=len(rows),
        success_rate=statistics.mean(x["passed"] for x in rows),
        constraint_violations=sum(len(x["violations"]) for x in rows),
        mean_tools=statistics.mean(len(x["tools"]) for x in rows),
        mean_seconds=statistics.mean(x["latency_s"] for x in rows),
        tokens=sum(x["input_tokens"] + x["output_tokens"] for x in rows),
        estimated_usd=sum(x["estimated_usd"] for x in rows)
        if all(x["estimated_usd"] is not None for x in rows)
        else None,
    )
    print(report)
    dest.write_text(json.dumps(dict(summary=report, cases=rows), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--mode", choices=["live", "basic"], default="live")
    parser.add_argument("--limit", type=int, choices=range(1, 41), default=40)
    parser.add_argument(
        "--pause",
        type=float,
        default=25,
        help="Seconds between independent cases, excluded from latency",
    )
    args = parser.parse_args()
    run(args.base, args.mode, args.limit, args.pause)
