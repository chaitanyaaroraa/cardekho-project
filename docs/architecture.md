# Architecture

## System overview

```
┌─────────────────┐      HTTP POST /recommend      ┌──────────────────────┐
│  Gradio UI      │  ─────────────────────────►    │  FastAPI backend     │
│  (port 7860)    │  ◄─────────────────────────    │  (port 8000)         │
│                 │        JSON response           │                      │
│ frontend.py     │                                │ backend.py           │
└─────────────────┘                                └──────────┬───────────┘
                                                              │ SELECT …
                                                              ▼
                                                   ┌──────────────────────┐
                                                   │  in-memory SQLite    │
                                                   │  (loaded from CSV    │
                                                   │   at startup)        │
                                                   └──────────┬───────────┘
                                                              │ csv.DictReader
                                                              ▼
                                                   ┌──────────────────────┐
                                                   │  data/cars.csv       │
                                                   │  (110 rows,          │
                                                   │   16 columns)        │
                                                   └──────────────────────┘
```

Three layers, one-way data flow. The CSV is the source of truth; the backend loads it once at import time and never writes back.

## Request lifecycle

1. **User submits the form** — Gradio slider + checkboxes + radio + dropdown.
2. **`submit()` is a generator** ([frontend/frontend.py](../frontend/frontend.py)) — yields 4-tuple UI updates so the form hides, a loading summary appears, then the summary streams word-by-word, then cards render.
3. **POST to `/recommend`** — payload is built from the 5 form values. See [api.md](api.md) for the exact shape.
4. **Backend runs a parameterized SQL query** — `_build_query` composes a `WHERE` clause from the supplied filters and an `ORDER BY` from the preference. All user input is bound via `?` placeholders.
5. **Filter-relaxation chain** kicks in if the strict query returns zero rows — see the next section.
6. **Response** — `{ status, count, match_quality, cars[] }` with up to 10 cars, each containing model, body_type, fuel_type, mileage_kmpl, power_bhp, safety_rating, prices, image_url, specs, features.
7. **Cards render** — `build_cards_html` produces a 3-3-3-1 grid with the 10th card centered alone on its own row.

## Filter-relaxation chain

A strict multi-filter query often returns zero rows (e.g., "Kia + Electric + under ₹10 Lakh"). Rather than show "No results", the backend progressively drops filters until it gets at least one:

| Step | Filters dropped                                      | `match_quality` label              |
|------|------------------------------------------------------|------------------------------------|
| 1    | none                                                 | `exact`                            |
| 2    | brand                                                | `relaxed: brand`                   |
| 3    | brand, fuel_type                                     | `relaxed: brand, fuel type`        |
| 4    | brand, fuel_type, use_case                           | `relaxed: brand, fuel type, use case` |
| 5    | brand, fuel_type, use_case, budget × 1.5             | `relaxed: widened budget +50%`     |
| 6    | everything                                           | `relaxed: all filters dropped`     |

The chain is defined as `_RELAXATION_CHAIN` in [backend.py](../backend/backend.py). The first step to yield ≥1 row wins — the response's `match_quality` field tells the caller which tier succeeded.

The **order matters**: least-important filters drop first. Brand is dropped before fuel type, because a user who wanted Electric but accepted another brand is better served than one who got their preferred brand but in the wrong fuel type. If you add a filter (say, transmission), think about where in this ordering it belongs before inserting it.

## Ranking (ORDER BY)

Preference drives the sort:

| Preference  | `ORDER BY`                                                       |
|-------------|------------------------------------------------------------------|
| Mileage     | `mileage_kmpl DESC, safety_rating DESC`                          |
| Performance | `power_bhp DESC, safety_rating DESC`                             |
| Balanced    | `safety_rating DESC, ABS(ex_showroom_price - ?) ASC`             |
| (anything else — including empty) | same as Balanced                               |

"Balanced" prefers safe cars closest to the user's stated budget. The `ABS(...)` expression injects the budget (in rupees) as a second parameter at the end of the param list — see `order_params` in `_build_query`. If you modify the ORDER BY, keep the param ordering `where_params + order_params` intact.

## The budget sentinel

The slider maxes at 75. `budget == 75` means "₹75+ Lakh — no upper bound". The backend implements this as:

```python
if effective_budget < 75:   # i.e., strictly less than 75
    where_clauses.append("ex_showroom_price <= ?")
```

So sliding to 75 drops the price filter entirely. The frontend's budget-chip display adds a `+` suffix at 75 to make this visible to the user.

Note: `effective_budget = budget × multiplier`. At step 5 of the relaxation chain, `multiplier=1.5`. A user budget of 50 × 1.5 = 75 → filter drops. This is intentional, not a bug — if the strict query gave nothing at ₹50 Lakh, showing "all cars sorted by preference" is better than nothing.

## Schema-sync contract

Three places all agree on the field names for a request:

1. **Gradio form inputs** in [frontend/frontend.py](../frontend/frontend.py) (`budget`, `use_case`, `preference`, `brand`, `fuel_type`).
2. **Payload construction** inside `submit()` — the dict posted to `/recommend`.
3. **Pydantic `RecommendRequest` model** in [backend/backend.py](../backend/backend.py).

Adding a form field is a three-place change. If you change any one without the others, either the UI silently drops the field (Pydantic ignores it) or Pydantic 422-rejects the request. Tests at [tests/test_recommend_api.py](../tests/test_recommend_api.py) exercise this contract.

A similar three-place contract exists for the car catalogue columns:

1. **`data/cars.csv`** header row.
2. **`CREATE TABLE cars`** in `_init_db()`.
3. **`SELECT` column list** in `_build_query`.

See [data-schema.md](data-schema.md) for the column reference.

## What's not in the architecture (yet)

- **No real LLM.** `SUMMARY_TEXT` is hardcoded. Replacing it with a streaming LLM call is a drop-in: change the word-by-word loop in `submit()` to consume a streaming API response.
- **No persistence of user choices.** Every `/recommend` call is independent.
- **No pagination.** `LIMIT 10` is hardcoded in `_build_query`'s SQL string. The card grid assumes 10 results max; extending this means rewriting `build_cards_html`'s 3-3-3-1 layout.
- **No auth, no rate limiting, no CORS whitelist.** Local-dev only.
