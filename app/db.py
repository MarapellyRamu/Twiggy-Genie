import hashlib
import os
import secrets
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import JSON, Float, ForeignKey, create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
url = os.getenv("DATABASE_URL", "sqlite:///twiggy.db").replace(
    "postgresql://", "postgresql+psycopg://", 1
)
vercel = os.getenv("VERCEL") == "1"
if (vercel or os.getenv("PRODUCTION") == "1") and not url.startswith(
    "postgresql+psycopg://"
):
    raise RuntimeError("PostgreSQL required")


def connection_options(dsn):
    parsed = make_url(dsn)
    if parsed.get_backend_name() != "postgresql":
        return {}
    if parsed.host not in ("127.0.0.1", "localhost", "db") and parsed.query.get(
        "sslmode"
    ) not in {"require", "verify-ca", "verify-full"}:
        raise RuntimeError("Remote PostgreSQL requires TLS")
    return dict(
        pool_size=2,
        max_overflow=3,
        pool_timeout=8,
        pool_recycle=240,
        pool_pre_ping=True,
        connect_args=dict(prepare_threshold=None, connect_timeout=8),
    )


engine = create_engine(url, hide_parameters=True, **connection_options(url))


class Base(DeclarativeBase):
    pass


class RequestCount(Base):
    __tablename__ = "request_counts"
    key: Mapped[str] = mapped_column(primary_key=True)
    minute: Mapped[int] = mapped_column(index=True)
    count: Mapped[int]


class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(primary_key=True)
    info: Mapped[dict] = mapped_column(JSON)


class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    info: Mapped[dict] = mapped_column(JSON)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str | None] = mapped_column(unique=True)
    password: Mapped[str | None]
    profile: Mapped[dict] = mapped_column(JSON)
    cart: Mapped[dict] = mapped_column(JSON, default=dict)
    limits: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(default=0)
    preview: Mapped[dict] = mapped_column(JSON, default=dict)
    chat: Mapped[list] = mapped_column(JSON, default=list)


class Token(Base):
    __tablename__ = "tokens"
    digest: Mapped[str] = mapped_column(primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[float] = mapped_column(Float(53))


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created: Mapped[float] = mapped_column(Float(53))
    snapshot: Mapped[dict] = mapped_column(JSON)
    cancelled: Mapped[bool] = mapped_column(default=False)


class Problem(ValueError):
    pass


bearer = ContextVar("bearer", default="")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def issue(s, u):
    s.flush()
    value = secrets.token_urlsafe(32)
    s.add(Token(digest=digest(value), owner=u.id, expires=time.time() + 86400))
    return {"token": value}


@contextmanager
def account(write=True):
    with Session(engine) as s, s.begin():
        if write and engine.dialect.name == "sqlite":
            s.execute(text("BEGIN IMMEDIATE"))
        lookup = (
            select(User, Token.expires)
            .join(Token, Token.owner == User.id)
            .where(Token.digest == digest(bearer.get()))
        )
        if write:
            lookup = lookup.with_for_update(of=User)
        row = s.execute(lookup).first()
        if not row or row.expires <= time.time():
            raise Problem("unauthorized")
        yield s, row[0]
