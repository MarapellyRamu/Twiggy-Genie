import collections
import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

from sqlalchemy.orm import Session

from .db import Dish, Restaurant, engine

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip"
HASH = "c05d33d4d9099778d618b759b38c6c995690047e83b50cb12ba56ad35ce5c68f"
ALL = {"peanut", "tree_nut", "dairy", "egg", "soy", "shellfish", "gluten"}
CITIES = {"Hyderabad", "Chennai", "Bengaluru", "Delhi", "Pune", "Mumbai"}


def check(ok):
    if not ok:
        raise ValueError("Dataset integrity check failed")


def data():
    p = Path("twiggy.zip")
    raw = (
        p.read_bytes() if p.exists() else urllib.request.urlopen(URL, timeout=45).read()
    )
    check(hashlib.sha256(raw).hexdigest() == HASH)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return [
            json.loads(z.read("twiggy_genie_v1/" + name + ".json"))
            for name in ("restaurants", "dishes", "intents")
        ]


def seed():
    rs, ds, ints = data()
    ids = {r["id"] for r in rs}
    check(
        len(rs) == len(ids) == 120
        and len(ds) == len({x["id"] for x in ds}) == 3000
        and len(ints) == 40
    )
    check(
        {x["city"] for x in rs} == CITIES
        and collections.Counter(x["restaurant_id"] for x in ds) == {k: 25 for k in ids}
    )
    check(all(v is not None and v != "" for x in rs + ds for v in x.values()))
    for r in rs:
        check(
            -90 <= r["lat"] <= 90
            and -180 <= r["lng"] <= 180
            and type(r["is_open"]) == bool
            and r["open_hours"]
        )
        del r["description"]
    for d in ds:
        check(
            isinstance(d["allergens"], list)
            and set(d["allergens"]) <= ALL
            and d["veg_type"] in {"egg", "veg", "nonveg"}
            and type(d["jain_friendly"]) == bool
            and type(d["price"]) == int
            and d["price"] > 0
            and d["prep_minutes"] > 0
            and 0 <= d["spice_level"] <= 5
        )
    with Session(engine) as s, s.begin():
        for model, rows in [(Restaurant, rs), (Dish, ds)]:
            existing = {x.id: x for x in s.query(model)}
            for x in rows:
                row = existing.get(x["id"]) or model(id=x["id"])
                row.info = x
                if model == Dish:
                    row.restaurant_id = x["restaurant_id"]
                s.add(row)
            s.flush()
    print(
        len(rs),
        len(ds),
        len(ints),
        collections.Counter(r["is_open"] for r in rs),
        collections.Counter(d["veg_type"] for d in ds),
    )


if __name__ == "__main__":
    seed()
