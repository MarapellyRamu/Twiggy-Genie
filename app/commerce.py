import math
import re
import secrets
import time
from contextvars import ContextVar
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

from .db import Dish, Order, Problem, Restaurant
from .seed import ALL, CITIES

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree nuts": "tree_nut",
    "tree nut": "tree_nut",
    "milk": "dairy",
    "eggs": "egg",
    "soya": "soy",
    "shell fish": "shellfish",
    "wheat": "gluten",
}


def normalize(values):
    result = set()
    for v in values:
        k = re.sub(r"[ _-]+", " ", v.strip().lower())
        k = ALIASES.get(k, k)
        if k in {"nut", "nuts"}:
            result.update(["peanut", "tree_nut"])
        elif k in ALL:
            result.add(k)
        else:
            raise ValueError("unknown allergen")
    return sorted(result)


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    city: str
    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=20)
    budget: int = Field(default=5000, ge=1, le=100000, strict=True)
    address: str = Field(default="City centre", min_length=2, max_length=160)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def city_name(cls, v):
        if v.title() not in CITIES:
            raise ValueError("unsupported city")
        return v.title()

    @field_validator("allergens")
    @classmethod
    def canonical(cls, v):
        return normalize(v)


def require(ok, msg):
    if not ok:
        raise Problem(msg)


def compatible(d, diet, avoid):
    kind = d.get("veg_type")
    return (
        kind in {"veg", "egg", "nonveg"}
        and isinstance(d.get("allergens"), list)
        and set(d["allergens"]) <= ALL
        and not set(avoid).intersection(d["allergens"])
        and not (kind == "egg" and "egg" in avoid)
        and (
            diet == "nonveg"
            or (kind == "veg" and (diet != "jain" or d.get("jain_friendly") is True))
            or (kind == "egg" and diet == "eggetarian")
        )
    )


def travel(r, p, center):
    lat, lng = (
        (p["lat"], p["lng"])
        if p.get("lat") is not None and p.get("lng") is not None
        else center
    )
    km = 111.2 * math.hypot(
        lat - r["lat"], (lng - r["lng"]) * math.cos(math.radians(lat))
    )
    return math.ceil(km * 3)


def catalog(s, u):
    rows = [
        r.info
        for r in s.scalars(select(Restaurant))
        if r.info["city"] == u.profile["city"]
    ]
    require(rows, "city_unavailable")
    center = [sum(r[k] for r in rows) / len(rows) for k in ("lat", "lng")]
    return {
        r["id"]: {**r, "travel_minutes": travel(r, u.profile, center)} for r in rows
    }


def cap(u):
    return min(u.profile["budget"], u.limits.get("budget", 100000))


def item(u, r, d):
    lim = u.limits
    avoid = set(u.profile["allergens"]) | set(lim.get("avoid", []))
    require(r and r["is_open"] is True, "closed_or_outside_city")
    require(
        all(
            compatible(d, diet, avoid)
            for diet in [u.profile["diet"], *lim.get("diets", [])]
        ),
        "diet_or_allergen_conflict",
    )
    eta = d["prep_minutes"] + r["travel_minutes"]
    require(eta <= lim.get("eta", 100000), "eta_exceeded")
    return {**d, "eta": eta, "restaurant": r["name"], "cuisine": r["cuisine"]}


def words(value):
    return " ".join(re.findall(r"\w+", value.casefold()))


def search(
    s,
    u,
    query="",
    cuisine="",
    city="",
    diet=None,
    allergens=None,
    min_spice=0,
    max_spice=5,
    max_price=100000,
    min_rating=0,
    max_eta=100000,
    restaurant_id=None,
    limit=20,
    match_text="",
    exact_price=None,
):
    rs = catalog(s, u)
    if city:
        require(city.title() == u.profile["city"], "change_profile_city_first")
    if restaurant_id:
        require(restaurant_id in rs, "restaurant_not_found")
    try:
        avoid = normalize(allergens or [])
    except ValueError:
        raise Problem("unknown_allergen")
    # Resolve explicit references against the catalog BEFORE filtering/ranking.
    # A closed kitchen or incompatible dish must not turn into a near match.
    phrase = f" {words(match_text)} "
    named_kitchens = {
        k
        for k, r in rs.items()
        if f" {words(r['name'])} " in phrase or f" {k.lower()} " in phrase
    }
    if not named_kitchens and re.search(
        r"\bfrom\s+(?!the (?:menu|list|results|options)\b)|\br\d{3}\b", match_text, re.I
    ):
        return dict(dishes=[], restaurants=[])
    if named_kitchens:
        rs = {k: r for k, r in rs.items() if k in named_kitchens}
    rs = {
        k: r
        for k, r in rs.items()
        if (not restaurant_id or k == restaurant_id)
        and cuisine.lower() in r["cuisine"].lower()
    }
    hits = []
    rows = list(s.scalars(select(Dish).where(Dish.restaurant_id.in_(rs))))
    requested_id = re.search(r"\bd\d{4}\b", phrase)
    named_dish = ""
    # Restaurant names such as Biryani Express may describe a completely
    # different menu. Retain broad discovery for direct MCP kitchen queries.
    food_query = bool(
        match_text
        and re.fullmatch(
            r"(?:(?:chicken|paneer|egg|mutton|veg dum) )?(?:biryani|dosa|rice|idli|vada|curry|paneer|chicken|paratha|chaat|noodles|roll|puri|samosa)",
            query.strip(),
            re.IGNORECASE,
        )
    )
    if match_text:
        names = {words(row.info["name"]) for row in rows}
        matches = [n for n in names if f" {n} " in phrase]
        named_dish = max(matches, key=len, default="")
        if any(n not in named_dish for n in matches):
            return dict(dishes=[], restaurants=[])
    for row in rows:
        d = row.info
        r = rs[row.restaurant_id]
        if exact_price is not None and d["price"] != exact_price:
            continue
        if requested_id and d["id"].lower() != requested_id[0]:
            continue
        if named_dish and words(d["name"]) != named_dish:
            continue
        if (
            not named_dish
            and not requested_id
            and query.lower()
            not in (
                d["name"]
                if food_query
                else d["name"] + " " + r["name"] + " " + r["cuisine"]
            ).lower()
        ):
            continue
        if not (
            min_spice <= d["spice_level"] <= max_spice
            and d["price"] <= min(cap(u), max_price)
            and min(d["rating"], r["rating"]) >= min_rating
            and compatible(d, diet or "nonveg", avoid)
        ):
            continue
        try:
            x = item(u, r, d)
        except Problem:
            continue
        if x["eta"] <= max_eta:
            hits.append(x)
    hits = sorted(hits, key=lambda d: (-d["rating"], d["eta"], d["id"]))[:limit]
    return dict(
        dishes=hits,
        restaurants=[
            rs[k]
            for k in dict.fromkeys(
                [restaurant_id] if restaurant_id else [d["restaurant_id"] for d in hits]
            )
        ],
    )


def cart(s, u):
    rs = catalog(s, u)
    lines = []
    for key, n in u.cart.items():
        require(type(n) == int and 1 <= n <= 20, "invalid_quantity")
        row = s.get(Dish, key)
        require(row, "dish_not_found")
        lines.append({**item(u, rs.get(row.restaurant_id), row.info), "quantity": n})
    require(len({x["restaurant_id"] for x in lines}) <= 1, "one_restaurant_per_cart")
    total = sum(x["price"] * x["quantity"] for x in lines)
    require(total <= cap(u), "budget_exceeded")
    return dict(
        items=lines,
        total=total,
        budget=cap(u),
        eta=max([x["eta"] for x in lines], default=0),
        address=u.profile["address"],
        city=u.profile["city"],
        version=u.version,
        limits=u.limits,
    )


def invalidate(u):
    u.preview = {}
    u.version += 1


# Populated only by the authenticated, in-process chat client. The SDK
# inherits this request-local object when its transport task starts.
chat_guard = ContextVar("chat_guard", default=None)


def merge_limits(existing, rules):
    limits = existing.copy()
    for field in ("budget", "eta"):
        if field in rules:
            limits[field] = min(limits.get(field, 100000), rules[field])
    if rules.get("diet"):
        limits["diets"] = sorted(set(limits.get("diets", [])) | {rules["diet"]})
    if rules.get("avoid"):
        limits["avoid"] = sorted(
            set(limits.get("avoid", [])) | set(normalize(rules["avoid"]))
        )
    return limits


def edit(s, u, key, n, mode="add", replacement=None):
    require(
        type(n) == int and 0 <= n <= 20 and (n or mode == "set"), "invalid_quantity"
    )
    guard = chat_guard.get()
    if guard:
        require(u.version == guard["version"], "cart_changed_review_first")
        if guard.get("selection"):
            latest = u.chat[-1].get("selection") if u.chat else None
            require(
                latest and latest["id"] == guard["selection"],
                "options_changed_search_again",
            )
        for rules in guard.get("rules", []):
            u.limits = merge_limits(u.limits, rules)
    c = u.cart.copy()
    if mode != "add":
        require(key in c, "item_not_in_cart")
    if mode == "swap":
        del c[key]
        key = replacement
    if n:
        c[key] = n + (c.get(key, 0) if mode != "set" else 0)
    else:
        del c[key]
    u.cart = c
    invalidate(u)
    saved = cart(s, u)
    if guard and guard.get("dish"):
        expected = guard["dish"]
        actual = next((d for d in saved["items"] if d["id"] == key), None)
        require(
            actual
            and all(
                actual[k] == expected[k]
                for k in ("name", "restaurant_id", "price", "spice_level", "eta")
            ),
            "options_changed_search_again",
        )
    return dict(cart=saved)


def preview(s, u, stage=1):
    snap = cart(s, u)
    require(snap["items"], "empty_cart")
    code = secrets.token_urlsafe(32)
    u.preview = dict(
        confirmation_id=code,
        cart=snap,
        expires=time.time() + 300,
        stage=stage,
        high_value=snap["total"] > 2000,
    )
    return u.preview


STATES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def status(o):
    age = time.time() - o.created
    duration = o.snapshot["eta"] * 60
    index = sum(age >= t for t in [30, 120, duration * 0.7, duration])
    return dict(
        order_id=o.id,
        status="CANCELLED" if o.cancelled else STATES[index],
        created=o.created,
        cart=o.snapshot,
    )


def place(s, u, code):
    p = u.preview
    require(p and p["confirmation_id"] == code, "invalid_confirmation")
    require(p["expires"] > time.time(), "expired_confirmation")
    snap = cart(s, u)
    require(snap == p["cart"], "stale_confirmation")
    if p["high_value"] and p["stage"] == 1:
        return preview(s, u, 2)
    o = Order(
        id=secrets.token_urlsafe(16),
        owner=u.id,
        created=time.time(),
        snapshot=snap,
        cancelled=False,
    )
    s.add(o)
    u.cart = {}
    u.limits = {}
    invalidate(u)
    return dict(order=status(o))


def orders(s, u, key=None, cancel=False):
    q = select(Order).where(Order.owner == u.id).order_by(Order.created.desc())
    if key:
        q = q.where(Order.id == key)
    if key or cancel:
        o = s.scalar(q.limit(1))
        require(o, "order_not_found")
        if cancel:
            require(key and status(o)["status"] in STATES[:2], "cannot_cancel")
            o.cancelled = True
        return dict(order=status(o))
    return dict(orders=[status(o) for o in s.scalars(q.limit(50))])
