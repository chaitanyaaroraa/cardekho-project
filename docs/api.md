# API Reference

Base URL: `http://localhost:8000` (local dev).

## `POST /recommend`

Returns the top 10 cars matching the user's filters, ordered by preference.

### Request

**Content-Type:** `application/json`

```json
{
  "budget": 15.0,
  "use_case": ["City", "Family"],
  "preference": "Balanced",
  "brand": ["Hyundai", "Tata"],
  "fuel_type": ["Petrol", "Hybrid"]
}
```

| Field         | Type            | Required | Notes                                                                                       |
|---------------|-----------------|----------|---------------------------------------------------------------------------------------------|
| `budget`      | `float`         | yes      | In Lakhs (₹). Converted to rupees internally as `budget × 100000`. Value `75` is a sentinel meaning "no upper bound". |
| `use_case`    | `string[]`      | no (default `[]`) | Any subset of: `City`, `Highway`, `Off-road`, `Family`, `Daily Commute`. OR'd via `use_cases LIKE '%...%'`. |
| `preference`  | `string`        | no (default `"Balanced"`) | One of: `Mileage`, `Performance`, `Balanced`. Anything else falls back to Balanced's ORDER BY. |
| `brand`       | `string[]` or `null` | no  | Any subset of the 8 brand choices. `"No Preference"` is silently stripped.                  |
| `fuel_type`   | `string[]` or `null` | no  | Any subset of: `Petrol`, `Diesel`, `CNG`, `Electric`, `Hybrid`.                             |

Validation is via Pydantic (`RecommendRequest` in [backend.py](../backend/backend.py)). Missing required fields → `422 Unprocessable Entity`.

### Response (success)

**HTTP 200** — always, as long as the request validates. Zero matches is still 200.

```json
{
  "status": "ok",
  "count": 10,
  "match_quality": "exact",
  "cars": [
    {
      "id": 56,
      "model_name": "Tata Nexon",
      "variant_name": "Creative",
      "model_variant_name": "Tata Nexon Creative",
      "body_type": "Compact SUV",
      "fuel_type": "Petrol",
      "mileage_kmpl": 17.4,
      "power_bhp": 118,
      "safety_rating": 5.0,
      "ex_showroom_price": 1200000,
      "on_road_price": 1392000,
      "image_url": "https://upload.wikimedia.org/wikipedia/commons/2/25/Tata_Nexon_Blue_Dual_Tone.jpg",
      "specs": "Engine: 1.2L Turbo | Power: 118bhp | Torque: 170Nm | Transmission: 6MT | Mileage: 17.4 kmpl",
      "features": "6 Airbags | 10.25-inch Touchscreen | Sunroof | Wireless Charging | Auto Climate"
    }
    // … up to 9 more
  ]
}
```

| Field           | Meaning                                                                                      |
|-----------------|----------------------------------------------------------------------------------------------|
| `status`        | Always `"ok"` on 200.                                                                        |
| `count`         | Number of cars in `cars[]`. Bounded at 10 by `LIMIT 10` in the SQL.                          |
| `match_quality` | Which relaxation tier produced the results. See [architecture.md](architecture.md#filter-relaxation-chain). Values: `exact`, `relaxed: brand`, `relaxed: brand, fuel type`, `relaxed: brand, fuel type, use case`, `relaxed: widened budget +50%`, `relaxed: all filters dropped`, `none`. |
| `cars[]`        | Each row has 14 fields. `specs` and `features` are pipe-separated strings; the rest are typed. |

### Response (empty catalogue)

If `data/cars.csv` is empty (not typical), the chain exhausts and:

```json
{ "status": "ok", "count": 0, "match_quality": "none", "cars": [] }
```

### Errors

| Status | When                                                      | Body                                        |
|--------|-----------------------------------------------------------|---------------------------------------------|
| 422    | Pydantic validation failure (missing `budget`, wrong type) | FastAPI default validation error JSON        |
| 500    | `sqlite3.Error` during query execution                    | `{"detail": "Database error: ..."}`         |

Network-level errors (connection refused, timeout) are handled client-side by the Gradio frontend and surfaced as an in-UI error box.

## Startup

`_init_db()` runs at import time. If `data/cars.csv` is missing, the backend raises `RuntimeError` before accepting requests. There is no healthcheck endpoint.

## Example

```bash
curl -s -X POST http://localhost:8000/recommend \
  -H 'Content-Type: application/json' \
  -d '{"budget": 10, "use_case": ["City"], "preference": "Mileage", "fuel_type": ["CNG"]}' | jq
```

## What's not implemented

- No `GET /recommend` — POST only.
- No `/cars/{id}` detail endpoint.
- No pagination (`offset`, `limit` params). The `LIMIT 10` is fixed in SQL.
- No authentication or rate limiting.
