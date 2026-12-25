import os
import socket
import tempfile
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from alembic import command
from alembic.config import Config

tmp = tempfile.TemporaryDirectory(dir=".")
os.environ.update(
    DATABASE_URL=os.getenv("TWIGGY_TEST_URL")
    or "sqlite:///" + Path(tmp.name, "test.db").resolve().as_posix(),
    PRODUCTION="0",
    VERCEL="0",
    DIRECT_DATABASE_URL="",
    PUBLIC_ORIGIN="https://twiggy.example.test",
    GROQ_API_KEY="",
)
from app.db import engine
from app.main import app
from app.seed import seed


@pytest.fixture(scope="session", autouse=True)
def server():
    command.upgrade(Config("alembic.ini"), "head")
    seed()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        svc = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        t = threading.Thread(target=svc.run, kwargs=dict(sockets=[sock]), daemon=True)
        t.start()
        for _ in range(200):
            if svc.started:
                break
            time.sleep(0.05)
        with httpx.Client(base_url=url, timeout=30, trust_env=False) as client:
            yield client
        svc.should_exit = True
        t.join(6)
    engine.dispose()
    tmp.cleanup()


@pytest.fixture
def user(server):
    def make(**kw):
        profile = dict(city="Bengaluru", diet="nonveg", allergens=[], budget=10000)
        profile.update(kw)
        r = server.post("/api/eval/token", json=profile)
        assert r.status_code == 200, r.text
        return {"Authorization": "Bearer " + r.json()["token"]}

    return make


@pytest.fixture
def call(server):
    def op(h, name, **args):
        return server.post("/api/tools/" + name, json=args, headers=h).json()

    return op
