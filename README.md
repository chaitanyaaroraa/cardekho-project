# CarDekho — AI Car Recommender

Answer 5 questions, get the 10 best-matching cars from a 100-row Indian catalogue, plus an AI-written shortlist of the top 3 with one-line reasons for each.

---

## Quick Start (under 2 minutes)

**1. Get a free Gemini API key** from https://aistudio.google.com/apikey

**2. Add it to `backend/.env`:**

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash-lite
```

**3. From the project root, run:**

```bash
python startup.py
```

**4. Open http://localhost:7860**

That's it. `startup.py` installs dependencies, boots the backend on `:8000` and the frontend on `:7860`, and shuts both down cleanly on `Ctrl+C`. Requires Python 3.10+.

---

## What I Built and Why

Two screens, one job — take a confused buyer from "I don't know what to buy" to a confident shortlist:

1. **Form** — budget slider (₹5–75L+), use case (city / highway / family), priority (mileage / performance / balanced), optional brand and fuel type. Fits on one screen, no scrolling.
2. **Results** — form disappears, 10 matched cars render in a 3-3-3-1 card grid, and an AI summary streams in above the grid picking the top 3 with one-line explanations tied to the user's actual filters.

**Backend pipeline:**

- 100+ Indian cars loaded from CSV into in-memory SQLite at startup. This was a time-constraint decision — with more time, the real CarDekho dataset would have been used instead of a hand-curated CSV.
- `/recommend` builds a parameterised SQL query from whichever filters the user set. If zero rows come back, a **relaxation chain** progressively drops filters (brand → fuel → use case → widen budget +50% → drop budget) until at least one car matches. The response carries a `match_quality` label.
- `/summary` streams a Gemini-generated top-3 explanation via direct REST calls to `:streamGenerateContent?alt=sse`. No SDK, no LangChain.

### What I Deliberately Cut

- **Real car images.** CSV has plausible-looking CDN URLs that 404. Cards fall back to a branded peach gradient. Scraping cardekho.com for every variant wasn't worth the time-box.
- **Persistent storage.** SQLite is `:memory:`. CSV is the source of truth, reloaded on every restart.
- **Vector search.** Overkill for 100 rows. Hybrid SQL + vector rerank is the right move at scale, premature here.
- **Auth, saved searches, comparison views, deep links.** Out of scope for the core "confused → confident" flow.
- **Tests.** One manual pass on the happy path and the empty-results path. That's it.
- **A React frontend.** Gradio gets a themed, usable UI in ~150 lines. Lost some layout flexibility, kept the time-box.

---

## Tech Stack and Why

| Choice              | Why                                                                       |
|---------------------|----------------------------------------------------------------------------|
| Python end-to-end   | One language, fast iteration with Claude Code                              |
| FastAPI             | Pydantic validation, native `StreamingResponse`, almost no boilerplate     |
| In-memory SQLite    | Zero setup, real SQL (not pandas), trivial migration to disk when needed   |
| Gradio              | Themed UI in ~150 lines instead of building React from scratch             |
| Direct Gemini REST  | No SDK, no agent framework — `requests.post(stream=True)` + SSE in ~30 LOC |
| No DB server        | `:memory:` SQLite means nothing extra to install or run                    |

---

## AI vs. Manual

**AI wrote ~95% of the code.** I drove the product decisions, schema, prompts, and architecture; Claude Code (Sonnet 4.6 / Opus 4.7) did the typing.

**Where AI helped most**

- Scaffolded the FastAPI + Gradio skeleton in one pass.
- The ~580 lines of CarDekho-themed CSS — would have taken a full day by hand.
- Generated the 100-row CSV with realistic specs, prices, mileages, safety ratings.
- Restructured my loose prompts into tighter ones before executing them. This was the biggest unlock — I'd ask Claude to rewrite my prompt in its preferred format, then run that. Output quality jumped noticeably.

**Where AI got in the way**

- Kept hallucinating CarDekho CDN image URLs that look real but 404. I gave up and shipped the gradient fallback.
- Sometimes over-engineered: pulled in defensive try/excepts, feature-flag scaffolding, helper abstractions I didn't ask for. I cut those.
- Default Gradio layouts always assumed scrolling was fine. Had to push back hard for "one screen, no scroll, results replace form."

**Where I drove manually**

- The CarDekho brand palette (real hex codes from cardekho.com, not whatever Claude guessed).
- The 3-3-3-1 grid layout — looks more deliberate than a 4×3 dump.
- The filter-relaxation priority order — I specified what to drop first; didn't let Claude decide.
- The two-step UX (form vanishes → results take over). Claude's first pass kept both visible.

---

## With Another 4 Hours

In priority order:

1. **Real images.** Either scrape cardekho.com or use `placehold.co` with the model name as a branded fallback so cards never look broken.
2. **Comparison view.** Pick 2–3 cards from the results, get a side-by-side spec table.
3. **Surface `match_quality` in the UI.** A small banner like *"We widened your search to include cars outside your brand preference"* when the relaxation chain kicks in.
4. **Normalised persistent DB.** Move off `:memory:` to an on-disk, properly normalised schema — split `cars` into `brands`, `models`, `variants`, `specs`, `features`, etc., with foreign keys and indexes on filter columns. Scales to millions of rows with zero code change upstream.
5. **User database with conversation history.** Persist users, their past searches, and the shortlists they picked. Feed this history back into the agent as context so follow-up sessions aren't cold starts ("last time you looked at petrol SUVs under ₹15L — still relevant?").
6. **Agentic framework for plug-and-play models.** Replace the direct Gemini REST call with an abstraction layer (LangChain or CrewAI) so the LLM provider becomes a config switch — Gemini, GPT, Claude, or a local model should all work without touching `agent.py`. Also unlocks tool-calling, multi-step reasoning, and memory out of the box.
7. **Real eval of summary quality.** Sweep different prompts and models (2.5-flash-lite vs 2.5-flash vs 2.5-pro, and cross-provider once the agentic layer is in), eyeball the outputs side-by-side instead of trusting the first one that worked.
