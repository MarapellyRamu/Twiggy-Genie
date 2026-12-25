"""Public readiness probe. Anonymous access, fresh synthetic users, no saved credentials."""

import asyncio, sys
from urllib.parse import urlsplit
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

REQUIRED = set(
    "search_restaurants get_menu add_to_cart view_cart preview_order place_order track_order cancel_order".split()
)


async def probe(base):
    parsed = urlsplit(base)
    if parsed.scheme != "https" and parsed.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("HTTPS required")
    async with httpx.AsyncClient(base_url=base, timeout=40, trust_env=False) as c:
        assert (await c.get("/health")).json()["ok"]
        assert "Twiggy Genie" in (await c.get("/")).text
        assert (await c.post("/mcp")).status_code == 401
        body = dict(diet="veg", allergens=["peanuts"], city="Hyderabad", budget=500)
        a, b = [
            (await c.post("/api/eval/token", json=body)).raise_for_status().json()
            for _ in range(2)
        ]
        assert set(a) == {"token"} and a != b
        c.headers["Authorization"] = "Bearer " + a["token"]
        async with (
            streamable_http_client(base + "/mcp", http_client=c) as (r, w, _),
            ClientSession(r, w) as session,
        ):
            await session.initialize()
            tools = (await session.list_tools()).tools
            assert REQUIRED <= {
                t.name for t in tools if t.inputSchema and t.outputSchema
            }
            reply = await session.call_tool("search_restaurants", {"limit": 5})
            assert not reply.isError and reply.structuredContent["dishes"]
            assert all(
                x["veg_type"] == "veg"
                and "peanut" not in x["allergens"]
                and x["price"] <= 500
                for x in reply.structuredContent["dishes"]
            )
        print(
            "Public HTML, readiness, bearer gate, isolated tokens, MCP tools and filtered search passed"
        )


if __name__ == "__main__":
    asyncio.run(probe(sys.argv[1].rstrip("/")))
