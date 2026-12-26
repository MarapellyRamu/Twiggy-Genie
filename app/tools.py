import os
from typing import Annotated
from urllib.parse import urlsplit

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field, validate_call

from . import commerce as c
from .db import Problem, account, vercel

origin = (
    os.getenv("PUBLIC_ORIGIN")
    or (
        "https://" + os.environ["VERCEL_PROJECT_PRODUCTION_URL"]
        if vercel
        else "http://localhost:8000"
    )
).rstrip("/")
parsed = urlsplit(origin)
if (
    parsed.path
    or parsed.username
    or parsed.query
    or parsed.fragment
    or not parsed.hostname
    or parsed.scheme not in (["https"] if vercel else ["https", "http"])
):
    raise RuntimeError("Invalid PUBLIC_ORIGIN")
mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[parsed.netloc]
        if vercel
        else ["localhost:*", "127.0.0.1:*", parsed.netloc],
        allowed_origins=[origin] if vercel else [origin, "http://127.0.0.1:8000"],
    ),
)


class Line(BaseModel):
    id: str
    name: str
    restaurant_id: str
    restaurant: str
    cuisine: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    prep_minutes: int
    price: int
    eta: int
    quantity: int = 1


class Basket(BaseModel):
    items: list[Line]
    total: int
    budget: int
    eta: int
    version: int
    city: str
    address: str
    limits: dict


class Receipt(BaseModel):
    order_id: str
    status: str
    created: float
    cart: Basket


class Kitchen(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    travel_minutes: int


class Result(BaseModel):
    ok: bool = True
    error: str | None = None
    restaurants: list[Kitchen] | None = None
    dishes: list[Line] | None = None
    cart: Basket | None = None
    order: Receipt | None = None
    orders: list[Receipt] | None = None
    confirmation_id: str | None = None
    expires: float | None = None
    high_value: bool = False
    stage: int | None = None


registry = {}


def tool(fn):
    mcp.tool()(fn)
    registry[fn.__name__] = validate_call(fn)
    return fn


def run(func, *args, **kw):
    try:
        with account(func not in (c.cart, c.search)) as (s, u):
            out = func(s, u, *args, **kw)
            return Result(**({"cart": out} if func == c.cart else out))
    except Problem as ex:
        return Result(ok=False, error=str(ex))


Qty = Annotated[
    int, Field(strict=True, ge=1, le=20, description="Units, 1 to 20 per dish")
]
DishID = Annotated[
    str, Field(pattern=r"^D[0-9]{4}$", description="Dish ID from search or menu")
]


@tool
def search_restaurants(
    query: str = "",
    city: str = "",
    cuisine: str = "",
    diet: c.Diet | None = None,
    allergens: list[str] | None = None,
    min_spice: int = 0,
    max_spice: int = 5,
    max_price: int = 100000,
    min_rating: float = 0,
    max_eta: int = 100000,
    limit: Annotated[int, Field(ge=1, le=100)] = 20,
    match_text: Annotated[
        str,
        Field(
            max_length=500,
            description="Optional customer wording for exact dish and kitchen names or IDs",
        ),
    ] = "",
    exact_price: Annotated[int, Field(ge=1, description="Exact unit price in INR")]
    | None = None,
    restaurant_id: Annotated[str, Field(pattern=r"^R[0-9]{3}$")] | None = None,
) -> Result:
    """Find open restaurants and safe dishes. query is a substring of name or cuisine, city must match profile. diet and excluded allergens only narrow results. Spice 0–5, max_price INR per dish, min_rating 0–5 for both, max_eta minutes, limit counts dishes."""
    return run(c.search, **locals())


@tool
def get_menu(restaurant_id: Annotated[str, Field(pattern=r"^R[0-9]{3}$")]) -> Result:
    """Restaurant details and eligible menu by restaurant_id, e.g. R001. Closed kitchens have an empty menu."""
    return run(c.search, restaurant_id=restaurant_id, limit=25)


@tool
def add_to_cart(dish_id: DishID, quantity: Qty = 1) -> Result:
    """Add units to the cart. One restaurant per cart. Returns total in INR."""
    return run(c.edit, dish_id, quantity)


@tool
def edit_cart(
    dish_id: DishID,
    quantity: Annotated[int, Field(strict=True, ge=0, le=20)],
    replacement_id: DishID | None = None,
) -> Result:
    """Set absolute quantity (zero removes). Provide replacement_id with positive quantity for atomic swap."""
    return run(
        c.edit, dish_id, quantity, "swap" if replacement_id else "set", replacement_id
    )


@tool
def view_cart() -> Result:
    """Show current server prices, delivery details, constraints and total INR."""
    return run(c.cart)


@tool
def preview_order() -> Result:
    """Review nonempty cart. Show it to the user and wait for explicit consent. Expires in five minutes."""
    return run(c.preview)


@tool
def place_order(
    confirmation_id: Annotated[
        str,
        Field(
            min_length=1,
            max_length=100,
            description="Single-use ID from latest review or second challenge",
        ),
    ],
) -> Result:
    """Call only after fresh explicit approval. If stage=2, no order yet. Ask again and submit the new ID only after second approval."""
    return run(c.place, confirmation_id)


@tool
def track_order(order_id: str = "") -> Result:
    """Track by order_id, or omit for recent order history newest first."""
    return run(c.orders, order_id)


@tool
def cancel_order(
    order_id: Annotated[str, Field(min_length=1, max_length=64)],
) -> Result:
    """Cancel the specified order_id only if explicitly requested and still PLACED or ACCEPTED."""
    return run(c.orders, order_id, True)


def constrain(s, u, budget, eta, diet, avoid):
    lim = u.limits.copy()
    if budget is not None:
        lim["budget"] = budget
    if eta is not None:
        lim["eta"] = eta
    if diet:
        lim["diets"] = sorted(set(lim.get("diets", [])) | {diet})
    try:
        lim["avoid"] = sorted(set(lim.get("avoid", [])) | set(c.normalize(avoid or [])))
    except ValueError:
        raise Problem("unknown_allergen")
    u.limits = lim
    c.invalidate(u)
    try:
        return dict(cart=c.cart(s, u))
    except Problem:
        if c.chat_guard.get() is not None:
            raise
        u.cart = {}
        return dict(cart=c.cart(s, u), error="incompatible_cart_cleared", ok=False)


@tool
def set_constraints(
    budget: Annotated[int, Field(gt=0, le=100000)] | None = None,
    eta: Annotated[int, Field(gt=0)] | None = None,
    diet: c.Diet | None = None,
    avoid: list[str] | None = None,
) -> Result:
    """Set current order budget (INR) or maximum eta minutes, add diet and avoid allergens. Cannot relax profile. Clears incompatible cart."""
    return run(constrain, budget, eta, diet, avoid)
