import asyncio
import json
import pytest
from app import agent
from test_agent import send


def planner(monkeypatch, name, **args):
    async def fake(messages, specs):
        fn = {"name": name, "arguments": json.dumps(args)}
        return {"choices": [{"message": {"tool_calls": [{"function": fn}]}}]}

    monkeypatch.setenv("GROQ_API_KEY", "mock")
    monkeypatch.setattr(agent, "completion", fake)


def saved(call, h):
    return call(h, "view_cart")["cart"]


def test_find_and_add_persists(server, user, call, monkeypatch):
    h = user(diet="veg", allergens=["peanuts"], budget=500)
    best = call(h, "search_restaurants", max_price=300, min_spice=3)["dishes"][0]
    planner(monkeypatch, "search_restaurants", prepare=False)
    events = send(
        server,
        h,
        "Find the best spicy vegetarian dish under ₹300 and add it to my cart",
    )
    trace = [e["result"] for e in events if e.get("tool") == "add_to_cart"]
    assert len(trace) == 1 and trace[0]["ok"]
    cart = saved(call, h)
    assert trace[0]["cart"] == cart and cart["items"][0]["id"] == best["id"]
    assert cart["total"] <= 300 and not call(h, "track_order")["orders"]
    assert [x.get("tool") for x in events if x.get("tool")][-2:] == [
        "add_to_cart",
        "view_cart",
    ]


@pytest.mark.parametrize("mode", ["basic", "wrong_id", "broad_query"])
def test_specific_variant_quantity_and_budget(server, user, call, monkeypatch, mode):
    h = user(diet="veg", budget=700)
    if mode == "wrong_id":
        planner(monkeypatch, "add_to_cart", dish_id="D0007", quantity=2)
    if mode == "broad_query":
        planner(monkeypatch, "search_restaurants", query="Medu Vada", portions=4)
    assert agent.servings("add one medu vada") == 1
    send(server, h, "Add one Medu Vada from Chaat Hub 1 at ₹343")
    cart = saved(call, h)
    assert [(d["id"], d["quantity"], d["price"]) for d in cart["items"]] == [
        ("D0006", 1, 343)
    ]
    send(server, h, "Make it two.")
    double = saved(call, h)
    assert double["items"][0]["quantity"] == 2 and double["total"] == 686
    events = send(server, h, "Make it three")
    assert any(e.get("result", {}).get("error") == "budget_exceeded" for e in events)
    assert saved(call, h) == double and not call(h, "track_order")["orders"]
    send(server, h, "Yes, confirm")
    assert not call(h, "track_order")["orders"]


def test_search_cannot_clear_or_mutate_cart(server, user, call, monkeypatch):
    h = user(diet="veg", budget=500)
    call(h, "add_to_cart", dish_id="D0006")
    before = saved(call, h)
    review = call(h, "preview_order")
    planner(monkeypatch, "search_restaurants", prepare=True, portions=2)
    res = send(server, h, "Find food for two under ₹100")
    assert all(
        x.get("tool") not in ("add_to_cart", "set_constraints", "edit_cart")
        for x in res
    )
    assert saved(call, h) == before
    planner(monkeypatch, "add_to_cart", dish_id="D0007")
    send(server, h, "Show me options, don't add anything")
    assert saved(call, h) == before
    assert not call(h, "track_order")["orders"]
    assert call(h, "place_order", confirmation_id=review["confirmation_id"])["ok"]


@pytest.mark.parametrize(
    "request_text",
    [
        "Add one Medu Vada from Chaat Hub 1 for ₹344",
        "Add one Medu Vada from Missing Kitchen 5 for ₹343",
        "Add one Chettinad Chicken from Chaat Hub 1 at ₹286",
        "Add one imaginary entree from Chaat Hub 1 at ₹343",
    ],
)
def test_never_substitute(server, user, call, monkeypatch, request_text):
    h = user(diet="veg", budget=500)
    planner(monkeypatch, "search_restaurants", prepare=True, query="")
    send(server, h, request_text)
    assert not saved(call, h)["items"] and not call(h, "track_order")["orders"]


def test_unverified_write_never_shows_success(server, user, call, monkeypatch):
    real = agent.ClientSession.call_tool

    async def lost(self, name, arguments=None, **kw):
        if name == "add_to_cart":
            return await real(self, "view_cart", {})
        return await real(self, name, arguments, **kw)

    monkeypatch.setattr(agent.ClientSession, "call_tool", lost)
    h = user()
    events = send(server, h, "Find and add the best eligible dish")
    added = next(e["result"] for e in events if e.get("tool") == "add_to_cart")
    assert not added["ok"] and not saved(call, h)["items"]


@pytest.mark.parametrize("temporary", [False, True])
def test_reject_chicken_before_cart_mutation(
    server, user, call, monkeypatch, temporary
):
    h = user(diet="nonveg" if temporary else "veg", allergens=["peanuts"], budget=700)
    if temporary:
        assert call(h, "set_constraints", diet="veg")["ok"]
    assert call(h, "add_to_cart", dish_id="D0006")["ok"]
    before = saved(call, h)
    planner(monkeypatch, "view_cart")
    events = send(server, h, "Add chicken biryani under Rs 300")
    assert {e["tool"] for e in events if "tool" in e} == {"search_restaurants"}
    dishes = [d for e in events for d in e.get("result", {}).get("dishes") or []]
    assert dishes and all(
        d["veg_type"] == "veg" and "peanut" not in d["allergens"] and d["price"] <= 300
        for d in dishes
    )
    reply = events[-1]["message"].lower()
    assert "chicken" in reply and "vegetarian" in reply and "alternative" in reply
    assert saved(call, h) == before and not call(h, "track_order")["orders"]


@pytest.mark.parametrize(
    "suffix",
    [
        "but do not order it",
        "but don't place the order",
        "without checking out",
        "without placing an order",
        "but no checkout",
    ],
)
def test_checkout_negation_scope(suffix):
    assert agent.cart_intent("add medu vada, " + suffix) == "add"
    assert agent.NO_CHECKOUT.search(suffix)
    assert agent.cart_intent("don't order or add medu vada") == "browse"


@pytest.mark.parametrize("suffix", ["but do not order it", "without checking out"])
def test_add_without_checkout(server, user, call, monkeypatch, suffix):
    h = user(diet="veg", budget=500)
    if suffix != "without checking out":
        planner(monkeypatch, "preview_order")
    events = send(
        server, h, "Add one Medu Vada from Chaat Hub 1 at Rs 343 to my cart, " + suffix
    )
    assert not any(x.get("tool") in {"preview_order", "place_order"} for x in events)
    assert "Added" in events[-1]["message"]
    assert [(x["id"], x["quantity"]) for x in saved(call, h)["items"]] == [("D0006", 1)]
    assert "Preview" in send(server, h, "Confirm order")[-1]["message"]
    assert not call(h, "track_order")["orders"]


def test_negative_add_and_failed_constraints_reply(server, user, call, monkeypatch):
    h = user(diet="veg")
    planner(monkeypatch, "add_to_cart", dish_id="D0006")
    assert send(server, h, "Show Medu Vada, don't add or order it")[-1]["message"]
    assert not saved(call, h)["items"]
    events = send(server, h, "Order under Rs 0")
    assert events[-2]["result"]["ok"] is False
    assert events[-1]["message"]


def test_empty_planner_and_trace_only_reply(server, user, monkeypatch):
    h = user()

    async def empty(messages, specs):
        return {"choices": [{"message": {}}]}

    monkeypatch.setenv("GROQ_API_KEY", "mock")
    monkeypatch.setattr(agent, "completion", empty)
    assert send(server, h, "Help me choose")[-1]["clarify"]

    async def incomplete(turn, token):
        yield agent.event(tool="view_cart", result={"ok": True})

    monkeypatch.setattr(agent, "drive", incomplete)

    async def read():
        return [
            json.loads(chunk[6:])
            async for chunk in agent.respond(agent.Turn(text="Help me choose"), "mock")
        ]

    assert asyncio.run(read())[-1]["message"]
