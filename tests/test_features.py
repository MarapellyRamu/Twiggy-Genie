from test_agent import send
from test_cart_chat import planner, saved


def test_hinglish(server, user, call, monkeypatch):
    h = user(budget=700)
    planner(monkeypatch, "preview_order")
    events = send(server, h, "Mujhe ₹300 ke andar spicy veg biryani chahiye.")
    assert any(e.get("tool") == "search_restaurants" for e in events)
    for e in events:
        for d in e.get("result", {}).get("dishes") or []:
            assert (
                d["price"] <= 300 and d["veg_type"] == "veg" and d["spice_level"] >= 3
            )
    assert not saved(call, h)["items"]
    send(server, h, "Peanut allergy hai, peanuts mat add karna.")
    assert "peanut" in saved(call, h)["limits"]["avoid"]
    assert call(h, "add_to_cart", dish_id="D0006")["ok"]
    send(server, h, "Isko do kar do.")
    assert saved(call, h)["total"] == 686
    send(server, h, "Isko teen kar do")
    assert saved(call, h)["total"] == 686
    assert send(server, h, "Cart dikhao.")[-2]["tool"] == "view_cart"
    send(server, h, "Preview order")
    for phrase in (
        "Order abhi place mat karna.",
        "Haan confirm kar do",
        "haan",
        "confirm mat karna",
    ):
        events = send(server, h, phrase)
        assert events[-1]["message"] and not any(
            e.get("tool") == "place_order" for e in events
        )
    assert not call(h, "track_order")["orders"]


def test_meals(server, user, call, monkeypatch):
    h = user(diet="veg", allergens=["peanuts"], budget=500)
    call(h, "set_constraints", eta=60)
    before = saved(call, h)
    planner(monkeypatch, "place_order")
    for meal in ("Breakfast", "Lunch", "Evening snack", "Dinner"):
        events = send(server, h, meal + " ideas")
        assert not any("usage" in e for e in events)
        assert [e["tool"] for e in events if "tool" in e] == [
            "view_cart",
            "search_restaurants",
        ]
        result = events[-2]["result"]
        assert result["dishes"] and all(
            d["price"] <= 500
            and d["veg_type"] == "veg"
            and "peanut" not in d["allergens"]
            and d["eta"] <= 60
            for d in result["dishes"]
        )
        assert all(
            r["city"] == "Bengaluru" and r["is_open"] for r in result["restaurants"]
        )
    assert saved(call, h) == before and not call(h, "track_order")["orders"]


def test_spice(server, user, call, monkeypatch):
    h = user(diet="veg", allergens=["peanuts"], budget=700)
    for live in [False, True]:
        if live:
            planner(monkeypatch, "search_restaurants", min_spice=4, prepare=False)
        for phrase, lo, hi in [
            ("mild food", 0, 2),
            ("less spicy food", 0, 2),
            ("not spicy", 0, 0),
            ("spicy food", 3, 5),
            ("kam teekha", 0, 2),
        ]:
            events = send(server, h, "Find " + phrase)
            dishes = [
                d for e in events for d in e.get("result", {}).get("dishes") or []
            ]
            assert dishes and all(
                lo <= d["spice_level"] <= hi
                and d["veg_type"] == "veg"
                and "peanut" not in d["allergens"]
                and d["price"] <= 700
                for d in dishes
            ), phrase
    assert not saved(call, h)["items"]


def test_personal_meals(server, user, call):
    h, other = user(), user()

    def ideas(headers):
        return [
            d["id"]
            for d in send(server, headers, "Lunch ideas")[-2]["result"]["dishes"]
        ]

    original = ideas(h)
    favorite = original[-1]
    assert len(original) > 1
    assert call(h, "add_to_cart", dish_id=favorite)["ok"]
    order = call(
        h, "place_order", confirmation_id=call(h, "preview_order")["confirmation_id"]
    )["order"]
    assert ideas(h)[0] == favorite
    assert ideas(other) == original
    assert call(h, "cancel_order", order_id=order["order_id"])["ok"]
    assert ideas(h) == original
