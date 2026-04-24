# Data Schema — `data/cars.csv`

110 rows, 16 columns. UTF-8, comma-delimited, pipe-separated multi-value fields. This file is loaded once at backend startup into an in-memory SQLite table called `cars`.

## Column reference

| #  | Column                 | SQL type  | Required | Description                                                                                                  |
|----|------------------------|-----------|----------|--------------------------------------------------------------------------------------------------------------|
| 1  | `id`                   | INTEGER (PK) | yes   | Unique sequential ID starting from 1.                                                                         |
| 2  | `model_name`           | TEXT      | yes      | Brand + model, e.g. `"Tata Nexon"`. The backend's brand filter uses `LIKE '{brand}%'` against this column, so `"Maruti Suzuki Swift"` would be matched by brand `"Maruti"`. |
| 3  | `variant_name`         | TEXT      | yes      | Trim name, e.g. `"Creative"`, `"ZXi+"`, `"LXi CNG"`.                                                          |
| 4  | `model_variant_name`   | TEXT (UNIQUE) | yes  | `model_name + " " + variant_name`. **Must be unique** across the whole file — the SQL schema enforces this. |
| 5  | `specs`                | TEXT      | yes      | Pipe-separated spec string: `Engine: X \| Power: Xbhp \| Torque: XNm \| Transmission: X \| Mileage: X kmpl`. Must be quoted in CSV since it contains pipes and may contain commas. |
| 6  | `features`             | TEXT      | yes      | Pipe-separated top features, e.g. `"6 Airbags \| Sunroof \| Auto Climate"`. 3–5 items.                        |
| 7  | `safety_rating`        | REAL      | yes      | Global/Bharat NCAP star rating, `0.0`–`5.0`. Use `0` for untested. See "Realism rules" below.                 |
| 8  | `city`                 | TEXT      | yes      | One of: Delhi, Mumbai, Bengaluru, Chennai, Hyderabad, Pune, Kolkata, Ahmedabad. Purely informational — no filter uses it. |
| 9  | `ex_showroom_price`    | INTEGER   | yes      | Price in rupees (no commas, no symbols). E.g., `850000` = ₹8.5 Lakh. **The budget filter compares against this column.** |
| 10 | `on_road_price`        | INTEGER   | yes      | Typically 12–18% higher than ex-showroom. Shown to users but not filtered on.                                 |
| 11 | `image_url`            | TEXT      | yes      | Wikipedia Commons URL. Shared across a model's variants (one image per model).                                |
| 12 | `body_type`            | TEXT      | yes      | One of: `Hatchback`, `Sedan`, `SUV`, `Compact SUV`, `MUV`, `Coupe`, `Convertible`, `Pickup`.                 |
| 13 | `fuel_type`            | TEXT      | yes      | One of: `Petrol`, `Diesel`, `CNG`, `Electric`, `Hybrid`. **Exact match** by the fuel filter — keep values in this exact set. |
| 14 | `use_cases`            | TEXT      | yes      | Pipe-separated tags from: `City`, `Highway`, `Off-road`, `Family`, `Daily Commute`. 1–4 tags. **Matched with `LIKE '%tag%'`** — the `\|` delimiter is load-bearing, don't replace it with commas. |
| 15 | `mileage_kmpl`         | REAL      | yes      | ARAI mileage in km/l. For Electric cars, `range_km / 10` (e.g. 465 km → `46.5`). See "Invariants" below.      |
| 16 | `power_bhp`            | INTEGER   | yes      | Max power in bhp.                                                                                             |

## Invariants

The CSV has internal consistency requirements that no code enforces — they exist by construction. Break them and filters/sorts will misbehave:

1. **`specs` ↔ `mileage_kmpl` / `power_bhp` must agree.**
   If `specs` says `"Mileage: 17.4 kmpl"`, then `mileage_kmpl` must be `17.4`. Same for `"Power: 118bhp"` → `power_bhp = 118`. The column fields exist separately because SQL can't filter on pipe-packed strings.

2. **`fuel_type` ↔ `specs` must agree.**
   If `specs` mentions `"Diesel"`, `fuel_type` must be `Diesel`. Same for Petrol, Hybrid. For CNG/Electric rows, specs uses `"X L CNG"` or `"Electric Motor"` respectively.

3. **`mileage_kmpl` for EVs uses the range/10 convention.**
   Electric cars have no kmpl. The agreed encoding is `mileage_kmpl = range_km / 10` so that electric cars still slot into a "Mileage"-preference ORDER BY sensibly (higher range wins). Example: Tata Nexon EV with 465 km range → `46.5`.

4. **`model_variant_name` uniqueness** is enforced by the SQL `UNIQUE` constraint — `_init_db()` will raise on duplicate rows.

5. **`use_cases` delimiter is `" | "` (space-pipe-space).**
   The backend matches with `LIKE '%City%'`, so substring matches work, but if you switch to `;` or `,` the pattern still matches incidentally — don't rely on that. Keep the pipe.

## Realism rules (for added rows)

- Don't invent 5-star safety ratings for cars known to score poorly under Global/Bharat NCAP. Use `0` for untested.
- Price buckets in the current catalogue:
  - ~30 rows under ₹10 Lakh (entry hatchbacks, compact sedans)
  - ~40 rows ₹10–25 Lakh (mid-SUVs, sedans, premium hatchbacks)
  - ~20 rows ₹25–50 Lakh (premium SUVs, executive sedans)
  - ~10 rows above ₹50 Lakh (luxury)
  - Plus 10 CNG/Electric rows tacked on at ids 101–110.
- All 8 `body_type` values must remain represented (including the single Coupe and single Convertible).

## Adding a column

Four places to update in lockstep:

1. `data/cars.csv` — header row + all rows must get the new field.
2. `CREATE TABLE cars` in [backend.py](../backend/backend.py)'s `_init_db()`.
3. The row tuple built inside the `csv.DictReader` comprehension (parsing + type coercion).
4. The `INSERT INTO cars VALUES (?,?,...)` placeholder count — add one `?`.
5. If the column should be returned to the frontend, add it to the `SELECT` in `_build_query`.
6. If the column should be filterable, add a branch to `_build_query`'s WHERE composition and a corresponding field to `RecommendRequest`. See the schema-sync contract in [architecture.md](architecture.md#schema-sync-contract).

## Source of these values

The catalogue reflects the Indian passenger-car market at the time of generation. Values are approximate (realistic, not exact) — prices, mileage figures, and feature lists are plausible for the segment but not pulled from any specific manufacturer API. Image URLs are Wikipedia Commons photos of each model; a handful of India-only models use their closest global lineage (e.g., XL6 → Ertiga image, Mahindra XUV400 EV → XUV300 image). See the conversation in `git log` for the specific fallbacks used.
