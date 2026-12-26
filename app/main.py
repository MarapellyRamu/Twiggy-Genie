import asyncio
import collections
import threading
import time
from contextvars import ContextVar

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.routing import Route

from .commerce import Profile, cart, invalidate, orders
from .db import (
    Dish,
    Problem,
    RequestCount,
    Token,
    User,
    account,
    bearer,
    digest,
    engine,
    issue,
)
from .tools import mcp, registry

mcp.streamable_http_app()


class MCPRoute:
    """One SDK transport lifetime per HTTP request, including cold invocations."""

    async def __call__(self, scope, receive, send):
        manager = StreamableHTTPSessionManager(
            app=mcp.session_manager.app,
            json_response=True,
            stateless=True,
            security_settings=mcp.settings.transport_security,
            max_request_body_size=131072,
        )
        async with manager.run():
            await manager.handle_request(scope, receive, send)


app = FastAPI()
hasher = PasswordHasher()
hits = collections.OrderedDict()
lock = threading.Lock()


LIMITS = {"auth": 20, "eval": 100, "chat": 60}


def shared_limit(ip, group):
    from sqlalchemy import delete
    from sqlalchemy.dialects.postgresql import insert

    minute = int(time.time() / 60)
    query = insert(RequestCount).values(
        key=digest(f"{ip}/{group}/{minute}"), minute=minute, count=1
    )
    query = query.on_conflict_do_update(
        index_elements=["key"], set_={"count": RequestCount.count + 1}
    ).returning(RequestCount.count)
    with engine.begin() as conn:
        count = conn.scalar(query)
        if count == 1:
            conn.execute(delete(RequestCount).where(RequestCount.minute < minute - 2))
        return count <= LIMITS[group]


def allowed(ip, path):
    with lock:
        now = time.monotonic()
        key = (ip, path)
        q = hits.setdefault(key, collections.deque())
        hits.move_to_end(key)
        if len(hits) > 5000:
            hits.popitem(last=False)
        while q and q[0] < now - 60:
            q.popleft()
        if len(q) >= LIMITS.get(path, 900):
            return False
        q.append(now)
        return True


chat_auth = ContextVar("chat_auth", default=None)


def auth():
    with Session(engine) as session:
        expiry = session.scalar(
            select(Token.expires).where(Token.digest == digest(bearer.get()))
        )
        if not expiry or expiry <= time.time():
            raise Problem("unauthorized")
        return expiry


class Gate:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or not path.startswith(("/api/", "/mcp")):
            return await self.app(scope, receive, send)

        def fail(code, msg):
            return JSONResponse(
                {"error": msg},
                code,
                headers={"WWW-Authenticate": "Bearer"} if code == 401 else {},
            )

        group = {
            "/api/signup": "auth",
            "/api/login": "auth",
            "/api/eval/token": "eval",
            "/api/chat": "chat",
        }.get(path, "general")
        ip = (scope.get("client") or ("unknown",))[0]
        if not allowed(ip, group) or (
            group in LIMITS
            and engine.dialect.name == "postgresql"
            and not await run_in_threadpool(shared_limit, ip, group)
        ):
            return await fail(429, "slow_down")(scope, receive, send)
        headers = Headers(scope=scope)
        length = headers.get("content-length", "0")
        if not length.isdecimal() or len(length) > 8 or int(length) > 131072:
            return await fail(413, "too_large")(scope, receive, send)
        scheme, _, value = headers.get("authorization", "").partition(" ")
        ctx = bearer.set(value if scheme.lower() == "bearer" else "")
        parent = chat_auth.get()
        proof = None
        try:
            # Only SDK calls nested in this verified chat may reuse its bearer
            # check. No client-supplied HTTP header can create this context.
            nested = (
                path == "/mcp"
                and parent
                and parent[0] == digest(bearer.get())
                and parent[1] > time.time()
            )
            if group not in ("auth", "eval") and not nested:
                try:
                    if not bearer.get():
                        raise Problem("unauthorized")
                    expiry = await run_in_threadpool(auth)
                    if group == "chat":
                        proof = chat_auth.set((digest(bearer.get()), expiry))
                except Problem:
                    return await fail(401, "unauthorized")(scope, receive, send)
            if scope["method"] in ("POST", "PUT", "PATCH"):
                data = bytearray()
                while True:
                    msg = await receive()
                    if msg["type"] == "http.disconnect":
                        return
                    if len(data) + len(msg.get("body", b"")) > 131072:
                        return await fail(413, "too_large")(scope, receive, send)
                    data.extend(msg.get("body", b""))
                    if not msg.get("more_body"):
                        break
                consumed = False

                async def buffered():
                    nonlocal consumed
                    if consumed:
                        return await receive()
                    consumed = True
                    return dict(type="http.request", body=bytes(data), more_body=False)

                reader = buffered
            else:
                reader = receive

            async def no_store(msg):
                if msg["type"] == "http.response.start":
                    msg.setdefault("headers", []).append(
                        (b"cache-control", b"private, no-store")
                    )
                await send(msg)

            await self.app(scope, reader, no_store)
        finally:
            if proof is not None:
                chat_auth.reset(proof)
            bearer.reset(ctx)


app.add_middleware(Gate)


@app.exception_handler(RequestValidationError)
async def validation(request, exc):
    return JSONResponse({"error": "invalid_input"}, 422)


@app.exception_handler(Problem)
async def problem(request, exc):
    return JSONResponse({"error": str(exc)}, 400)


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)


class Signup(Login):
    profile: Profile


def create(p, email=None, password=None):
    try:
        with Session(engine) as s, s.begin():
            u = User(profile=p.model_dump(), email=email, password=password)
            s.add(u)
            return issue(s, u)
    except IntegrityError:
        raise HTTPException(409, "Account unavailable")


@app.post("/api/eval/token")
def evaluation(p: Profile):
    return create(p)


@app.post("/api/signup")
def signup(body: Signup):
    return create(body.profile, body.email.lower(), hasher.hash(body.password))


@app.post("/api/login")
def login(body: Login):
    with Session(engine) as s, s.begin():
        u = s.scalar(select(User).where(User.email == body.email.lower()))
        try:
            if u and hasher.verify(u.password, body.password):
                return issue(s, u)
        except VerificationError:
            pass
        raise HTTPException(401, "Invalid login")


@app.post("/api/logout")
def logout():
    with account() as (s, u):
        s.delete(s.get(Token, digest(bearer.get())))
    return {"ok": True}


@app.get("/api/profile")
def profile():
    with account(False) as (s, u):
        return u.profile


@app.put("/api/profile")
def update(p: Profile):
    with account() as (s, u):
        u.profile = p.model_dump()
        u.limits = {}
        u.chat = []
        invalidate(u)
        cart(s, u)
        return u.profile


@app.post("/api/tools/{name}")
def operation(name: str, body: dict):
    if name not in registry:
        raise HTTPException(404)
    try:
        return registry[name](**body).model_dump(exclude_none=True)
    except ValidationError:
        raise HTTPException(422, "Invalid arguments")


@app.get("/health")
def health():
    with Session(engine) as s:
        if not s.get(Dish, "D0001"):
            raise HTTPException(503)
        return {"ok": True}


@app.get("/api/events")
async def events():
    import json

    def recent():
        with account(False) as (s, u):
            return orders(s, u)["orders"]

    async def feed():
        for _ in range(4):
            yield "data: " + json.dumps(await run_in_threadpool(recent)) + "\n\n"
            await asyncio.sleep(10)

    return StreamingResponse(
        feed(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.post("/api/chat")
async def chat(body: dict):
    from .agent import Turn, respond

    try:
        turn = Turn(**body)
    except ValidationError:
        raise HTTPException(422, "Invalid message")
    return StreamingResponse(
        respond(turn, bearer.get()),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"},
    )


app.router.routes.append(Route("/mcp", MCPRoute()))
# Register last so API and MCP handlers win. Vercel discovers this directory
# after the Vite build and can promote the files to its CDN.
app.frontend("/", directory="web/dist", fallback=None, check_dir=False)
