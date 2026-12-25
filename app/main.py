import asyncio
import collections
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers

from .commerce import Profile, cart, invalidate, orders
from .db import Dish, Problem, Token, User, account, bearer, digest, engine, issue
from .tools import mcp, registry

transport = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan)
hasher = PasswordHasher()
hits = collections.OrderedDict()
lock = threading.Lock()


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
        if len(q) >= ({"auth": 20, "eval": 100, "chat": 60}.get(path, 900)):
            return False
        q.append(now)
        return True


def auth():
    with account(False):
        pass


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
        if not allowed(scope["client"][0], group):
            return await fail(429, "slow_down")(scope, receive, send)
        headers = Headers(scope=scope)
        if int(headers.get("content-length", "0")) > 131072:
            return await fail(413, "too_large")(scope, receive, send)
        scheme, _, value = headers.get("authorization", "").partition(" ")
        ctx = bearer.set(value if scheme.lower() == "bearer" else "")
        try:
            if group not in ("auth", "eval"):
                try:
                    await run_in_threadpool(auth)
                except Problem:
                    return await fail(401, "unauthorized")(scope, receive, send)
            await self.app(scope, receive, send)
        finally:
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
        while True:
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


app.router.routes.extend(transport.routes)
if Path("web/dist/index.html").exists():
    app.mount("/", StaticFiles(directory="web/dist", html=True))
