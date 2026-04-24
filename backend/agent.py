# AI summary generator — direct Gemini REST streaming.
# Loads the API key lazily from os.environ so backend.py controls when env is loaded.

import json
import os
from typing import Iterator, List

import requests

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _format_car(idx: int, car: dict) -> str:
    price_lakh = (car.get("ex_showroom_price") or 0) / 100000
    return (
        f"{idx}. {car.get('model_variant_name')} | "
        f"₹{price_lakh:.2f} Lakh | {car.get('body_type')} | "
        f"{car.get('fuel_type')} | {car.get('mileage_kmpl')} kmpl | "
        f"{car.get('power_bhp')} bhp | Safety {car.get('safety_rating')}/5"
    )


def build_prompt(user_filters: dict, cars: List[dict]) -> str:
    budget = user_filters.get("budget", 0)
    use_case = ", ".join(user_filters.get("use_case") or []) or "Any"
    preference = user_filters.get("preference") or "Balanced"
    brand = ", ".join(user_filters.get("brand") or []) or "No preference"
    fuel = ", ".join(user_filters.get("fuel_type") or []) or "Any"

    car_lines = "\n".join(_format_car(i + 1, c) for i, c in enumerate(cars))

    return f"""You are a friendly CarDekho car-recommendation expert advising an Indian car buyer.

The user has shared these preferences:
- Budget: up to ₹{int(budget)} Lakh
- Use case: {use_case}
- Priority: {preference}
- Preferred brand: {brand}
- Fuel type: {fuel}

Our system has shortlisted these 10 cars from our database, already pre-filtered and ranked:

{car_lines}

Your job:
Pick the TOP 3 cars from the list above that best fit this user's needs. For each, write a single concise sentence (under 25 words) explaining why it suits them. Tie your reasoning to the user's specific preferences (budget, use case, priority, brand, fuel).

Respond in plain markdown exactly like this — no preamble, no closing notes:

**1. <Car Name>** — <one sentence, max 25 words>

**2. <Car Name>** — <one sentence>

**3. <Car Name>** — <one sentence>
"""


def stream_summary(user_filters: dict, cars: List[dict]) -> Iterator[str]:
    """Yield text chunks from Gemini's streaming endpoint."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()

    if not api_key or api_key == "your_gemini_api_key_here":
        yield "[Error] GEMINI_API_KEY is not set. Add it to backend/.env and restart the backend."
        return
    if not cars:
        yield "[Error] No cars supplied to summarise."
        return

    url = f"{GEMINI_BASE}/{model}:streamGenerateContent?alt=sse&key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": build_prompt(user_filters, cars)}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 600},
    }

    try:
        with requests.post(url, json=payload, stream=True, timeout=60) as resp:
            if resp.status_code != 200:
                yield f"[Error] Gemini API returned {resp.status_code}: {resp.text[:300]}"
                return
            for raw in resp.iter_lines():
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="ignore").strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[len("data:"):].strip()
                if not data_str or data_str == "[DONE]":
                    continue
                try:
                    chunk = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                for cand in chunk.get("candidates", []):
                    for part in (cand.get("content") or {}).get("parts", []):
                        text = part.get("text")
                        if text:
                            yield text
    except requests.exceptions.RequestException as e:
        yield f"[Error] Could not contact Gemini: {e}"
