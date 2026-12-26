from test_agent import send
from test_cart_chat import planner, saved

from app.agent import displayed, resolve_reference


def test_spoken_selection(server, user, call, monkeypatch):
    h = user(city="Hyderabad", budget=2000)
    planner(monkeypatch, "place_order", confirmation_id="invalid")

    def say(text, **kw):
        return send(server, h, text, voice=True, **kw)

    first = say("Find vegetarian biryani under 300 rupees without peanuts")
    cards = displayed([e["result"] for e in first if "result" in e])
    listing = next(e["list_id"] for e in first if e.get("list_id"))
    assert len(cards) >= 2 and all(d["price"] <= 300 for d in cards)
    say("Show my cart")
    for text in (
        "Add that one",
        "Add the first chicken biryani",
        "Add the first option at Rs 999",
        "I want that combo",
    ):
        if "combo" in text and sum("combo" in d["name"].lower() for d in cards) == 1:
            continue
        assert say(text)[-1]["clarify"]
    assert not saved(call, h)["items"]
    assert say("Add the second one", list_id=listing)[-1]["message"].startswith("Added")
    cart = saved(call, h)
    assert [d["id"] for d in cart["items"]] == [cards[1]["id"]]
    assert (
        cart["budget"] == 300
        and "peanut" in cart["limits"]["avoid"]
        and "veg" in cart["limits"]["diets"]
    )
    assert "budget" in say("Make it two")[-1]["message"]
    assert saved(call, h) == cart
    say("Remove that item")
    assert not saved(call, h)["items"]
    say("Find vegetarian biryani")
    assert say("Add the first option", list_id=listing)[-1]["clarify"]
    other = user(city="Hyderabad")
    assert send(server, other, "Add the first option", voice=True, list_id=listing)[-1][
        "clarify"
    ]
    assert not saved(call, h)["items"] and not saved(call, other)["items"]


def test_unique_cards_and_combo():
    def dish(k, name):
        return {
            "id": k,
            "name": name,
            "restaurant": "Test",
            "restaurant_id": "R001",
            "price": 120,
            "spice_level": 1,
            "eta": 15,
        }

    a, b = dish("D0001", "Dosa"), dish("D0002", "Dosa (Combo)")
    options = displayed([{"dishes": [a, a]}, {"dishes": [a, b]}])
    assert resolve_reference("add the second one", options) == b
    assert resolve_reference("i want that combo", options) == b
    assert resolve_reference("add the first combo", options) is None
    assert (
        resolve_reference("i want that combo", options + [dish("D0003", "Rice Combo")])
        is None
    )


def test_voice_edit_permissions(server, user, call, monkeypatch):
    h = user(budget=3500)
    planner(monkeypatch, "cancel_order", order_id="fake")
    assert call(h, "add_to_cart", dish_id="D0006")["ok"]
    send(server, h, "Make it two", voice=True)
    before = saved(call, h)
    assert before["total"] == 686
    send(server, h, "Make it three", voice=True, cart_version=before["version"] - 1)
    assert saved(call, h) == before
    for phrase in (
        "Find dosa",
        "Track my order",
        "Confirm order",
        "Cancel order",
        "Place the order",
        "Yes",
        "Checkout and pay",
    ):
        ev = send(server, h, phrase, voice=True)
        assert not any(
            e.get("tool") in ("place_order", "cancel_order", "edit_cart", "add_to_cart")
            for e in ev
        )
    assert saved(call, h) == before and not call(h, "track_order")["orders"]


def test_voice_menu_keeps_constraints(server, user, call):
    h = user(city="Hyderabad", budget=5000)

    def say(text, **kw):
        return send(server, h, text, voice=True, **kw)

    events = say(
        "Find mild vegetarian biryani under 400 rupees within 60 minutes without peanuts"
    )
    cards = displayed([x["result"] for x in events if "tool" in x])
    assert cards
    events = say("Show menu for the first restaurant")
    menu = next(e["result"]["dishes"] for e in events if e.get("tool") == "get_menu")
    assert menu and all(
        d["restaurant_id"] == cards[0]["restaurant_id"]
        and d["spice_level"] <= 2
        and d["eta"] <= 60
        and d["price"] <= 400
        and d["veg_type"] == "veg"
        and "peanut" not in d["allergens"]
        for d in menu
    )
    version = saved(call, h)["version"]
    say("Add the first option", cart_version=version)
    before = saved(call, h)
    assert before["items"][0]["id"] == menu[0]["id"] and before["limits"]["eta"] == 60
    say("Add the first option", cart_version=version)
    assert saved(call, h) == before
