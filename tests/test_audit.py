import asyncio
import httpx, pytest
from app import agent
from app.db import connection_options
from app.seed import seed
from app.main import app
from app.tools import origin


def test_cold_start_and_input(user):
    async def exercise():
        # No lifespan hooks. Each call enters via the real ASGI gate.
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=origin, headers=h
        ) as c:

            async def chunks():
                yield b" " * 70000
                yield b" " * 70000

            response = await c.post("/api/eval/token", content=chunks())
            assert response.status_code == 413
            msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
            headers = {"Accept": "application/json, text/event-stream"}
            for _ in range(2):
                result = await c.post("/mcp", json=msg, headers=headers)
                assert (
                    result.status_code == 200
                    and len(result.json()["result"]["tools"]) >= 8
                )
            result = await c.post(
                "/mcp",
                json=msg,
                headers={**headers, "Origin": "https://untrusted.invalid"},
            )
            assert result.status_code >= 400

    h = user()
    asyncio.run(exercise())


def test_filter_and_reseed(user, call):
    h = user(diet="veg")
    seed()
    rows = call(
        h,
        "search_restaurants",
        city="Bengaluru",
        cuisine="South Indian",
        min_spice=3,
        max_spice=4,
        max_price=343,
        min_rating=4,
        max_eta=100,
    )
    assert rows["dishes"]
    assert all(
        d["rating"] >= 4
        and d["cuisine"] == "South Indian"
        and d["price"] <= 343
        and 3 <= d["spice_level"] <= 4
        and d["eta"] <= 100
        for d in rows["dishes"]
    )
    assert not call(h, "search_restaurants", query="' OR 1=1 --")["dishes"]
    assert not call(h, "search_restaurants", city="Pune")["ok"]
    assert not call(h, "track_order", order_id="' OR 1=1 --")["ok"]
    assert not call(h, "add_to_cart", dish_id="D0001", user_id=7).get("ok")
    assert not call(h, "view_cart")["cart"]["items"]
    with pytest.raises(RuntimeError):
        connection_options("postgresql://example.org/db")


def test_retry(monkeypatch):
    calls = []

    async def retry(self, *args, **kw):
        calls.append(1)
        return httpx.Response(
            429 if len(calls) == 1 else 200,
            json={"usage": {"prompt_tokens": 10}},
            headers={"Retry-After": "0"},
            request=httpx.Request("POST", "https://example.test"),
        )

    monkeypatch.setenv("GROQ_API_KEY", "mock")
    monkeypatch.setattr(httpx.AsyncClient, "post", retry)
    assert asyncio.run(agent.completion([], []))["usage"]["prompt_tokens"] == 10
    assert len(calls) == 2


def test_genie_review_is_distinct(server, user, call):
    h = user()
    call(h, "add_to_cart", dish_id="D0001")
    external = call(h, "preview_order")
    r = server.post(
        "/api/chat",
        headers=h,
        json={"text": "confirm", "confirmation_id": external["confirmation_id"]},
    )
    assert "Preview your cart first" in r.text
    assert not call(h, "track_order")["orders"]


def test_eval_requires_provider(server, user):
    h = user()
    r = server.post("/api/chat", headers=h, json={"text": "search", "live": True})
    assert "Provider key missing" in r.text and "Groq" not in r.text


def test_retry_only_tool_generation(monkeypatch):
    calls = []

    async def fake(self, *args, **kw):
        calls.append(len(kw["json"]["messages"]))
        body = (
            {"error": {"code": "tool_use_failed"}}
            if len(calls) == 1
            else {"usage": {"prompt_tokens": 11}}
        )
        return httpx.Response(
            400 if len(calls) == 1 else 200,
            json=body,
            request=httpx.Request("POST", "https://example.test"),
        )

    monkeypatch.setenv("GROQ_API_KEY", "mock")
    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    assert asyncio.run(agent.completion([], []))["usage"]["prompt_tokens"] == 11
    assert calls == [0, 1]
