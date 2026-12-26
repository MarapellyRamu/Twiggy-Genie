import asyncio
import pytest
import httpx
from probe import check_assets
from evaluate import usage_cost
from test_agent import send
from test_cart_chat import saved, planner


def test_cost_by_model():
    usage = {"prompt_tokens": 29070, "completion_tokens": 2222}
    assert usage_cost(
        [{"model": "openai/gpt-oss-20b", "usage": usage}]
    ) == pytest.approx(0.00574182)
    assert usage_cost(
        [{"model": "openai/gpt-oss-120b", "usage": usage}]
    ) == pytest.approx((29070 * 0.33 + 2222 * 0.71) / 1e6)
    assert usage_cost([{"usage": usage}]) is None


def test_read_only_voice(server, user, call, monkeypatch):
    h = user()
    assert call(h, "add_to_cart", dish_id="D0006")["ok"]
    review = send(server, h, "Preview order")
    key = next(
        e["result"]["confirmation_id"]
        for e in review
        if e.get("tool") == "preview_order"
    )
    before = saved(call, h)
    for words in (
        "Confirm order",
        "Yes, confirm",
        "Cancel order",
        "Make it two",
        "Add biryani",
        "Preview order",
    ):
        ev = send(server, h, words, voice=True, confirmation_id=key)
        assert ev[-1]["clarify"] and not any(e.get("tool") for e in ev)
    planner(monkeypatch, "add_to_cart", dish_id="D0006")
    ev = send(server, h, "Find dosa under Rs 100", voice=True)
    assert all(
        e["tool"] in ("view_cart", "search_restaurants") for e in ev if "tool" in e
    )
    assert before == saved(call, h) and not call(h, "track_order")["orders"]


def test_biryani(server, user, call, monkeypatch):
    h = user(city="Hyderabad", diet="nonveg", budget=1000)
    planner(monkeypatch, "search_restaurants", query="vegetarian biryani", prepare=True)
    for words in ["Find vegetarian biryani", "Show veg biriyani for two under Rs 1000"]:
        ev = send(server, h, words)
        searches = [e["result"] for e in ev if e.get("tool") == "search_restaurants"]
        assert len(searches) == 1 and searches[0]["dishes"]
        assert all(
            "biryani" in d["name"].lower()
            and d["veg_type"] == "veg"
            and d["price"] <= 500
            for d in searches[0]["dishes"]
        )
    assert not saved(call, h)["items"]
    other = user(city="Bengaluru", diet="veg")
    events = send(server, other, "Add vegetarian biryani")
    assert (
        events[-1].get("alternative") and "No matching biryani" in events[-1]["message"]
    )
    assert not saved(call, other)["items"]


def test_swap_and_limits(server, user, call):
    h = user(budget=3000)
    dish = call(h, "search_restaurants", min_spice=4)["dishes"][0]
    assert call(h, "add_to_cart", dish_id=dish["id"], quantity=2)["ok"]
    before = saved(call, h)
    for text in ["Replace that", "Do not place the order", "Add food under Rs 1"]:
        send(server, h, text)
        assert saved(call, h) == before
    send(server, h, "Replace that with something less spicy")
    line = saved(call, h)["items"][0]
    assert line["quantity"] == 2 and line["spice_level"] <= 2
    assert (
        line["restaurant_id"] == dish["restaurant_id"]
        and not call(h, "track_order")["orders"]
    )


def test_reject_json_stylesheet():
    def respond(request):
        if request.url.path == "/":
            return httpx.Response(
                200,
                headers={"Content-Type": "text/html"},
                text='Twiggy Genie<link rel="stylesheet" href="/assets/app.css"><script src="/assets/app.js"></script>',
            )
        return httpx.Response(200, json={"detail": "missing"})

    async def run():
        async with httpx.AsyncClient(
            base_url="https://example.test", transport=httpx.MockTransport(respond)
        ) as c:
            with pytest.raises(
                AssertionError, match="css returned 200 application/json"
            ):
                await check_assets(c)

    asyncio.run(run())
