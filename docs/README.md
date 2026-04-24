# CarDekho Recommendation System — Documentation

A scaffolded AI car-recommendation MVP with a Gradio frontend and a FastAPI backend.
This folder is the entry point into the project's design docs.

## Index

| Doc                                   | What it covers                                                               |
|---------------------------------------|------------------------------------------------------------------------------|
| [architecture.md](architecture.md)    | System overview, data flow, filter-relaxation chain, schema-sync contract    |
| [api.md](api.md)                      | `POST /recommend` request/response contract, error modes                     |
| [data-schema.md](data-schema.md)      | `data/cars.csv` column reference and invariants                              |
| [development.md](development.md)      | Setup, running both processes, common change recipes, test commands          |

## What this project is

An Indian-market car recommendation system. The user picks budget, use case, preference, optional brand/fuel via a Gradio form; the backend filters a 110-row catalogue and returns the top 10, ordered by the user's preference. The frontend streams a (hardcoded) AI-style summary word-by-word and renders the results as a 3-3-3-1 card grid.

## What this project is **not**

- **No real ML model.** Ranking is rule-based SQL (`ORDER BY`). The "AI Summary" is hardcoded text — `SUMMARY_TEXT` in `frontend/frontend.py`.
- **Not a production deployment.** CORS is wide open, there's no auth, and the DB is in-memory SQLite rebuilt on every backend start.
- **Not a full CarDekho clone.** Image URLs point to Wikipedia Commons, the catalogue is a static 110-row CSV, and variant-level images are shared at the model level.

## Where to look next

- If you want to **change recommendation logic**: start with [architecture.md](architecture.md) → "Filter relaxation chain" and `_build_query` in `backend/backend.py`.
- If you want to **add a form field**: [development.md](development.md) → "Adding a form field" covers the 3-place change (Gradio input, payload, Pydantic model).
- If you want to **add cars**: [data-schema.md](data-schema.md) → column invariants.
- If you want to **restyle the UI**: see the "Frontend theming" section of the top-level [CLAUDE.md](../CLAUDE.md) — it's the canonical reference for CSS/theme work.
