# Development Guide

## Prerequisites

Python 3.10+ with these packages installed (there's no `requirements.txt` — install directly):

```bash
pip install fastapi "uvicorn[standard]" pydantic gradio requests pytest httpx
```

`pytest` and `httpx` are only needed for running tests.

## Running the app (two processes)

```bash
# Terminal 1 — backend (must start from backend/ so ../data/cars.csv resolves)
cd backend && uvicorn backend:app --reload --port 8000

# Terminal 2 — frontend
cd frontend && python frontend.py
```

Open `http://localhost:7860` in a browser. The Gradio UI POSTs to `http://localhost:8000/recommend`.

**If the backend startup fails with `CSV not found`**, you're launching from the wrong directory. `CSV_PATH` in [backend.py](../backend/backend.py) is `os.path.dirname(__file__) + "/../data/cars.csv"`, which only resolves correctly when `cwd == backend/` OR when running from anywhere but using the absolute path to `backend.py`.

## Running the tests

```bash
# from the project root
pytest tests/
```

Run a specific file:
```bash
pytest tests/test_query_builder.py -v
```

Run a specific test:
```bash
pytest tests/test_query_builder.py::test_budget_sentinel_at_75_drops_price_filter -v
```

The tests import `backend.py` and `frontend.py` directly — there's no subprocess or live server. The backend's `_init_db()` runs at import time and loads the real `data/cars.csv`, so tests assert on query logic rather than specific row contents where possible.

## Common change recipes

### Adding a form field (end-to-end)

Say you want to add a `transmission` filter. Three places to edit:

1. **Gradio input** in `frontend/frontend.py` — add a `gr.CheckboxGroup` near the other optional fields and wire it into the `submit_btn.click(inputs=[...])` list.

2. **Payload** in `submit()` — add `"transmission": transmission or []` to the dict posted to `/recommend`.

3. **Backend** in `backend/backend.py`:
   - Add `transmission: Optional[List[str]] = None` to `RecommendRequest`.
   - Add a `drop_transmission: bool = False` parameter to `_build_query`.
   - Add a new WHERE branch inside `_build_query` (model it on the `fuel_type` branch).
   - Decide where the new filter belongs in `_RELAXATION_CHAIN` — probably before `fuel_type` in priority.

If transmission also needs to be filterable in the DB, make sure `data/cars.csv` and the `CREATE TABLE` get a `transmission` column first. See [data-schema.md](data-schema.md#adding-a-column).

### Adding cars to the catalogue

Append rows to `data/cars.csv` matching the existing schema exactly. Restart the backend — `_init_db()` rebuilds the in-memory DB on startup.

Keep the invariants in [data-schema.md](data-schema.md#invariants). Most importantly: `model_variant_name` must be unique, and `specs` must agree with the separate numeric/categorical columns.

### Swapping the CSV for a different dataset

Point `CSV_PATH` at the new file. The schema must match exactly — 16 columns in the expected order. If the new file has extra columns, either add them to `CREATE TABLE` or ignore them (DictReader will quietly drop unmapped keys — the INSERT tuple construction is what dictates which columns get read).

### Replacing the hardcoded summary with a real LLM

`SUMMARY_TEXT` in `frontend/frontend.py` is a static string streamed word-by-word with `time.sleep(0.04)`. To swap in a real LLM:

1. Change `submit()`'s "Step 3" loop from iterating `SUMMARY_TEXT.split()` to iterating chunks from a streaming API (Anthropic Messages API, OpenAI chat completions, etc.).
2. Yield the same 5-tuple shape `(form, results, ai_summary, cards, new_search_btn)` at each chunk.
3. Keep the blinking cursor (`with_cursor=True`) during streaming, drop it (`with_cursor=False`) on the final yield with cards rendered.

See [claude-api](https://docs.anthropic.com/claude/reference/messages-streaming) docs for Anthropic streaming.

### Restyling the UI

Don't edit the theme object and CSS blindly — they layer together and the brand palette constants at [frontend/frontend.py](../frontend/frontend.py) lines 35–40 should be used via f-string, not duplicated as raw hex. The `:has(input:checked)` selectors for selected pill state have **seven** fallback variants because Gradio's DOM class names change between versions — don't consolidate them.

For the full theming contract see the **Frontend theming** section in the top-level [CLAUDE.md](../CLAUDE.md).

## Debugging tips

- **Backend SQL not matching expected rows?** Uncomment a `print(sql, params)` inside `_build_query` to see the composed query. All user input is parameterized, so the printed SQL is the template — substitute `?` with params by hand.
- **Frontend cards not rendering?** Check the browser console. `_car_card_html` uses server-side HTML generation, so if the browser shows raw markup, Gradio is not trusting the HTML — ensure you're returning a `gr.HTML` component's value, not a `gr.Markdown`.
- **Image URLs 404?** Cards have a CSS fallback gradient behind every image — broken URLs don't leave empty tops, they just show peach. See `.card-image` in the CSS.

## What's deliberately out of scope

- Containerization (no Dockerfile).
- Environment-based config (`API_URL`, `CSV_PATH` are hardcoded).
- A real persistence layer (SQLite is rebuilt on every startup).
- CI/CD (no `.github/workflows/`, no pre-commit hooks).

All of these are reasonable next steps but were kept out of the MVP scaffold.
