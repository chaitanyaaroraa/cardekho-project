# Run with: uvicorn backend:app --reload --port 8000
# (from the backend/ directory)
# Loads data/cars.csv into in-memory SQLite at startup, then serves filtered
# top-10 recommendations via dynamic SQL queries built from the form filters.

import csv
import os
import sqlite3
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel


def _load_env(path: str) -> None:
    """Minimal .env loader — populates os.environ from KEY=VALUE lines."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


_load_env(os.path.join(os.path.dirname(__file__), ".env"))

# Import after env load so agent.py can read keys lazily.
from agent import stream_summary  # noqa: E402

app = FastAPI(title="CarDekho Recommendation API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "cars.csv")
_DB = sqlite3.connect(":memory:", check_same_thread=False)
_DB.row_factory = sqlite3.Row


def _init_db() -> None:
    cur = _DB.cursor()
    cur.execute(
        """
        CREATE TABLE cars (
            id INTEGER PRIMARY KEY,
            model_name TEXT,
            variant_name TEXT,
            model_variant_name TEXT UNIQUE,
            specs TEXT,
            features TEXT,
            safety_rating REAL,
            city TEXT,
            ex_showroom_price INTEGER,
            on_road_price INTEGER,
            image_url TEXT,
            body_type TEXT,
            fuel_type TEXT,
            use_cases TEXT,
            mileage_kmpl REAL,
            power_bhp INTEGER
        )
        """
    )
    if not os.path.exists(CSV_PATH):
        raise RuntimeError(
            f"CSV not found at {CSV_PATH}. Generate data/cars.csv before starting the backend."
        )
    with open(CSV_PATH, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = [
            (
                int(r["id"]),
                r["model_name"],
                r["variant_name"],
                r["model_variant_name"],
                r["specs"],
                r["features"],
                float(r["safety_rating"] or 0),
                r["city"],
                int(r["ex_showroom_price"]),
                int(r["on_road_price"]),
                r["image_url"],
                r["body_type"],
                r["fuel_type"],
                r["use_cases"],
                float(r["mileage_kmpl"] or 0),
                int(r["power_bhp"] or 0),
            )
            for r in reader
        ]
    cur.executemany(
        "INSERT INTO cars VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    _DB.commit()


_init_db()


class RecommendRequest(BaseModel):
    budget: float
    use_case: List[str] = []
    preference: str = "Balanced"
    brand: Optional[List[str]] = None
    fuel_type: Optional[List[str]] = None


def _build_query(
    payload: RecommendRequest,
    *,
    drop_brand: bool = False,
    drop_fuel: bool = False,
    drop_use_case: bool = False,
    budget_multiplier: float = 1.0,
    drop_budget: bool = False,
):
    """Build a parameterized SQL query from the user's filter selections.

    All user-supplied values flow through `?` placeholders — never string
    interpolation — so the dynamic WHERE/ORDER BY composition stays safe
    from SQL injection.

    The drop_* and budget_multiplier flags let the caller relax filters
    progressively (see `recommend`) when the strict query yields zero rows.
    """
    where_clauses: List[str] = []
    where_params: list = []

    if not drop_budget:
        effective_budget = payload.budget * budget_multiplier
        # Slider value 75 represents "75+ Lakh" → no upper bound
        if effective_budget < 75:
            where_clauses.append("ex_showroom_price <= ?")
            where_params.append(int(effective_budget * 100000))

    if not drop_fuel and payload.fuel_type:
        placeholders = ",".join(["?"] * len(payload.fuel_type))
        where_clauses.append(f"fuel_type IN ({placeholders})")
        where_params.extend(payload.fuel_type)

    if not drop_use_case and payload.use_case:
        sub = " OR ".join(["use_cases LIKE ?"] * len(payload.use_case))
        where_clauses.append(f"({sub})")
        where_params.extend(f"%{u}%" for u in payload.use_case)

    if not drop_brand:
        brands = [b for b in (payload.brand or []) if b and b != "No Preference"]
        if brands:
            sub = " OR ".join(["model_name LIKE ?"] * len(brands))
            where_clauses.append(f"({sub})")
            where_params.extend(f"{b}%" for b in brands)

    pref = (payload.preference or "").lower()
    order_params: list = []
    if pref == "mileage":
        order = "mileage_kmpl DESC, safety_rating DESC"
    elif pref == "performance":
        order = "power_bhp DESC, safety_rating DESC"
    else:
        order = "safety_rating DESC, ABS(ex_showroom_price - ?) ASC"
        order_params.append(int(payload.budget * 100000))

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    sql = f"""
        SELECT id, model_name, variant_name, model_variant_name,
               body_type, fuel_type, mileage_kmpl, power_bhp,
               safety_rating, ex_showroom_price, on_road_price, image_url,
               specs, features
        FROM cars
        {where_sql}
        ORDER BY {order}
        LIMIT 10
    """
    return sql, where_params + order_params


# Filter-relaxation chain: try the strict query first, then drop filters one at
# a time until at least one car comes back. Order is least important → most
# important so we always show the best available match.
_RELAXATION_CHAIN = [
    ({}, "exact"),
    ({"drop_brand": True}, "relaxed: brand"),
    ({"drop_brand": True, "drop_fuel": True}, "relaxed: brand, fuel type"),
    ({"drop_brand": True, "drop_fuel": True, "drop_use_case": True}, "relaxed: brand, fuel type, use case"),
    ({"drop_brand": True, "drop_fuel": True, "drop_use_case": True, "budget_multiplier": 1.5}, "relaxed: widened budget +50%"),
    ({"drop_brand": True, "drop_fuel": True, "drop_use_case": True, "drop_budget": True}, "relaxed: all filters dropped"),
]


@app.post("/recommend")
def recommend(payload: RecommendRequest):
    cur = _DB.cursor()
    for kwargs, label in _RELAXATION_CHAIN:
        sql, params = _build_query(payload, **kwargs)
        try:
            cur.execute(sql, params)
        except sqlite3.Error as e:
            raise HTTPException(status_code=500, detail=f"Database error: {e}")
        cars = [dict(r) for r in cur.fetchall()]
        if cars:
            return {
                "status": "ok",
                "count": len(cars),
                "match_quality": label,
                "cars": cars,
            }
    # Only reachable if the cars table is empty.
    return {"status": "ok", "count": 0, "match_quality": "none", "cars": []}


class SummaryRequest(BaseModel):
    user_filters: RecommendRequest
    cars: List[dict]


@app.post("/summary")
def summary(payload: SummaryRequest):
    """Stream a Gemini-generated top-3 summary as plain text chunks."""
    user_filters = payload.user_filters.model_dump()

    def generate():
        for chunk in stream_summary(user_filters, payload.cars):
            yield chunk

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")
