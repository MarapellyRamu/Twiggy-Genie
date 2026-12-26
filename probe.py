"""Public readiness probe. Anonymous access, fresh synthetic users, no saved credentials."""

import asyncio, sys
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

REQUIRED = set(
    "search_restaurants get_menu add_to_cart view_cart preview_order place_order track_order cancel_order".split()
)


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("src"):
            self.urls[a["src"]] = "js"
        if tag == "link" and a.get("href"):
            rel = a.get("rel", "").split()
            if "stylesheet" in rel or a.get("as") == "style":
                self.urls[a["href"]] = "css"
            elif "modulepreload" in rel or a.get("as") == "script":
                self.urls[a["href"]] = "js"


async def check_assets(c):
    page = await c.get("/", headers={"Cache-Control": "no-cache"})
    assert (
        page.status_code == 200
        and page.headers.get("content-type", "").split(";")[0] == "text/html"
    )
    assert "Twiggy Genie" in page.text
    assets = Assets()
    assets.feed(page.text)
    types = {"css": {"text/css"}, "js": {"text/javascript", "application/javascript"}}
    assert set(assets.urls.values()) == set(types), "Missing JS or CSS reference"
    for path, kind in assets.urls.items():
        url = urljoin(str(page.url), path)
        assert urlsplit(url)[:2] == urlsplit(str(page.url))[:2]
        response = await c.get(url)
        mime = response.headers.get("content-type", "").split(";")[0].lower()
        assert response.status_code == 200 and mime in types[kind], (
            f"{kind} returned {response.status_code} {mime}"
        )
        assert response.content.strip() and not response.content.lstrip().startswith(
            (b"<", b'{"detail"')
        )
        print(urlsplit(url).path, response.status_code, mime)


async def probe(base):
    parsed = urlsplit(base)
    if parsed.scheme != "https" and parsed.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("HTTPS required")
    async with httpx.AsyncClient(base_url=base, timeout=40, trust_env=False) as c:
        assert (await c.get("/health")).json()["ok"]
        await check_assets(c)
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
