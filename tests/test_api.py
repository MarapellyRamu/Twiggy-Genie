import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy.orm import Session

from app.commerce import compatible
from app.db import Order, Token, User, digest, engine
from app.seed import data

rs, ds, _ = data()


def change(h, func):
    with Session(engine) as s, s.begin():
        t = s.get(Token, digest(h["Authorization"][7:]))
        func(s, s.get(User, t.owner), t)


def test_token(server, user):
    for headers in [{}, {"Authorization": "Bearer invalid"}]:
        assert server.post("/mcp", headers=headers).status_code == 401
    a = user(city="Hyderabad", diet="veg", allergens=["peanuts"], budget=500)
    assert server.get("/api/profile", headers=a).json()["allergens"] == ["peanut"]
    change(a, lambda s, u, t: setattr(t, "expires", 0))
    assert server.post("/mcp", headers=a).status_code == 401
    for args in [dict(city="Rome"), dict(user_id=1), dict(allergens=["unknown"])]:
        assert (
            server.post(
                "/api/eval/token", json={"city": "Delhi", "diet": "veg", **args}
            ).status_code
            == 422
        )


def test_auth(server):
    body = dict(email="test@example.com", password="only-tests")
    r = server.post(
        "/api/signup", json={**body, "profile": dict(city="Delhi", diet="veg")}
    )
    assert r.status_code == 200
    h = {
        "Authorization": "Bearer "
        + server.post("/api/login", json=body).json()["token"]
    }
    assert server.post("/api/logout", headers=h).is_success
    assert server.get("/api/profile", headers=h).status_code == 401


def test_guards(call, user):
    for diet in ["veg", "jain", "eggetarian", "nonveg"]:
        h = user(diet=diet, allergens=["PeAnUtS", "GroundNut"])
        hits = call(h, "search_restaurants", limit=100)["dishes"]
        assert hits and all(compatible(x, diet, ["peanut"]) for x in hits)
        for check in [
            lambda x: "peanut" in x["allergens"],
            lambda x: not compatible(x, diet, []),
        ]:
            x = next((x for x in ds[:500] if check(x)), None)
            if x:
                assert not call(h, "add_to_cart", dish_id=x["id"])["ok"]
    assert not call(h, "search_restaurants", query="missing123")["dishes"]
    assert "description" not in str(call(h, "get_menu", restaurant_id="R007"))
    closed = next(r for r in rs if not r["is_open"])
    assert (
        call(
            user(city=closed["city"]),
            "add_to_cart",
            dish_id=next(x["id"] for x in ds if x["restaurant_id"] == closed["id"]),
        )["error"]
        == "closed_or_outside_city"
    )
    for n in [-1, 0, 21, True]:
        assert call(h, "add_to_cart", dish_id="D0001", quantity=n).get("detail")
    assert call(h, "add_to_cart", dish_id="D9999")["error"] == "dish_not_found"
    assert (
        call(user(budget=342), "add_to_cart", dish_id="D0001")["error"]
        == "budget_exceeded"
    )


def test_confirm(server, user, call):
    a, b = user(), user()

    def review():
        return call(a, "preview_order")["confirmation_id"]

    def place(k, h=a):
        return call(h, "place_order", confirmation_id=k)

    assert call(a, "place_order").get("detail")
    call(a, "add_to_cart", dish_id="D0001")
    k = review()
    assert not place(k, b)["ok"] and not call(b, "view_cart")["cart"]["items"]
    call(a, "edit_cart", dish_id="D0001", quantity=2)
    assert not place(k)["ok"]
    k = review()
    assert server.put(
        "/api/profile",
        headers=a,
        json=dict(city="Bengaluru", diet="veg", address="New home", budget=5000),
    ).is_success
    assert not place(k)["ok"]
    k = review()
    change(a, lambda s, u, t: setattr(u, "preview", {**u.preview, "expires": 0}))
    assert place(k)["error"] == "expired_confirmation"
    k = review()
    with ThreadPoolExecutor(5) as ex:
        results = list(ex.map(place, [k] * 5))
    assert sum(x["ok"] for x in results) == 1 and not place(k)["ok"]
    orders = call(a, "track_order")["orders"]
    assert len(orders) == 1
    key = orders[0]["order_id"]
    assert not call(b, "cancel_order", order_id=key)["ok"]
    assert call(a, "cancel_order", order_id=key)["order"]["status"] == "CANCELLED"
    assert not call(a, "cancel_order", order_id=key)["ok"]


def test_high(user, call):
    a = user()
    call(a, "add_to_cart", dish_id="D0001", quantity=6)
    k = call(a, "preview_order")["confirmation_id"]
    second = call(a, "place_order", confirmation_id=k)
    assert second["stage"] == 2 and not call(a, "track_order")["orders"]
    assert not call(a, "place_order", confirmation_id=k)["ok"]
    o = call(a, "place_order", confirmation_id=second["confirmation_id"])["order"]
    for age, state in [
        (35, "ACCEPTED"),
        (130, "PREPARING"),
        (o["cart"]["eta"] * 50, "OUT_FOR_DELIVERY"),
        (100000, "DELIVERED"),
    ]:
        change(
            a,
            lambda s, u, t: setattr(
                s.get(Order, o["order_id"]), "created", time.time() - age
            ),
        )
        assert (
            call(a, "track_order", order_id=o["order_id"])["order"]["status"] == state
        )
    assert not call(a, "cancel_order", order_id=o["order_id"])["ok"]


def test_protocol(server, user):
    async def one(h, n):
        async with (
            httpx.AsyncClient(headers=h, trust_env=False) as client,
            streamable_http_client(
                str(server.base_url) + "/mcp", http_client=client
            ) as (r, w, _),
            ClientSession(r, w) as session,
        ):
            await session.initialize()
            tools = (await session.list_tools()).tools
            names = "search_restaurants get_menu add_to_cart view_cart preview_order place_order track_order cancel_order".split()
            assert set(names) <= {t.name for t in tools} and all(
                t.outputSchema for t in tools
            )

            async def invoke(name, **kw):
                res = await session.call_tool(name, kw)
                assert not res.isError, res.content
                assert res.structuredContent["ok"], res.structuredContent
                return res.structuredContent

            await invoke(names[0])
            await invoke(names[1], restaurant_id="R001")
            await invoke(names[2], dish_id="D0001", quantity=n)
            assert (await invoke(names[3]))["cart"]["total"] == 343 * n
            k = (await invoke(names[4]))["confirmation_id"]
            key = (await invoke(names[5], confirmation_id=k))["order"]["order_id"]
            for name in names[6:]:
                await invoke(name, order_id=key)

    async def both():
        await asyncio.gather(one(user(), 1), one(user(), 2))

    asyncio.run(both())


def test_swap_and_rollback(user, call):
    h = user()
    call(h, "add_to_cart", dish_id="D0001")
    assert not call(
        h, "edit_cart", dish_id="D0001", quantity=2, replacement_id="D9999"
    )["ok"]
    updated = call(h, "edit_cart", dish_id="D0001", quantity=2, replacement_id="D0013")[
        "cart"
    ]
    assert updated["total"] == 572 and len(updated["items"]) == 1
    assert call(h, "edit_cart", dish_id="D0013", quantity=0)["cart"]["total"] == 0
    assert not compatible({"veg_type": "veg"}, "veg", [])
    assert not compatible({"veg_type": "unknown", "allergens": []}, "nonveg", [])
    assert not compatible({"veg_type": "egg", "allergens": []}, "veg", [])
    assert compatible({"veg_type": "egg", "allergens": []}, "eggetarian", [])


def test_constraints(user, call):
    h = user(budget=500)
    call(h, "add_to_cart", dish_id="D0001")
    key = call(h, "preview_order")["confirmation_id"]
    r = call(h, "set_constraints", budget=300)
    assert not r["ok"] and not r["cart"]["items"]
    assert not call(h, "place_order", confirmation_id=key)["ok"]
    assert not call(h, "add_to_cart", dish_id="D0001")["ok"]
    assert call(h, "set_constraints", budget=5000)["cart"]["budget"] == 500
    assert not call(h, "search_restaurants", max_eta=1)["dishes"]
