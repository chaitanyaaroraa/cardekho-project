# Run with: python frontend.py
# Requires the backend running at http://localhost:8000

import re
from html import escape

import gradio as gr
import requests

API_URL = "http://localhost:8000/recommend"
SUMMARY_URL = "http://localhost:8000/summary"

USE_CASES = ["City", "Highway", "Off-road", "Family", "Daily Commute"]
PREFERENCES = ["Mileage", "Performance", "Balanced"]
BRANDS = ["Maruti Suzuki", "Hyundai", "Tata", "Mahindra", "Toyota", "Honda", "Kia", "No Preference"]
FUEL_TYPES = ["Petrol", "Diesel", "CNG", "Electric", "Hybrid"]

# Official CarDekho brand palette (from cardekho.com):
#   Primary:     #FF531C  (CarDekho orange-red — logo & CTA)
#   Primary hov: #E63E0A
#   Dark text:   #24272C  (Shark — headings)
#   Body text:   #4A4F57
#   Background:  #FAFAFA  (Alabaster — page bg)
#   Card bg:     #FFFFFF
#   Divider:     #E8EAED

PRIMARY = "#FF531C"
PRIMARY_DARK = "#E63E0A"
TEXT_DARK = "#24272C"
TEXT_BODY = "#4A4F57"
BG_PAGE = "#FAFAFA"
DIVIDER = "#E8EAED"

CUSTOM_CSS = f"""
/* ================== GLOBAL ================== */
body, .gradio-container {{
    background: {BG_PAGE} !important;
    color: {TEXT_DARK} !important;
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
}}
.gradio-container {{
    max-width: 1180px !important;
    margin: 0 auto !important;
    padding: 0 18px 24px 18px !important;
}}

/* Ensure default text color everywhere is dark (fixes white-on-white) */
.gradio-container, .gradio-container *:not(#cardekho-header):not(#cardekho-header *):not(#find-btn):not(.logo-badge):not(.tag) {{
    color: {TEXT_DARK};
}}

/* ================== HEADER ================== */
#cardekho-header {{
    background: linear-gradient(135deg, #FF6A3D 0%, {PRIMARY} 45%, {PRIMARY_DARK} 100%);
    border-radius: 14px;
    padding: 18px 28px;
    margin: 14px 0 18px 0;
    box-shadow:
        0 10px 28px -8px rgba(255, 83, 28, 0.45),
        0 2px 4px rgba(36, 39, 44, 0.06),
        inset 0 1px 0 rgba(255, 255, 255, 0.22);
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: #FFFFFF !important;
}}
#cardekho-header *, #cardekho-header h1, #cardekho-header p {{
    color: #FFFFFF !important;
}}
#cardekho-header .brand {{
    display: flex; align-items: center; gap: 14px;
}}
#cardekho-header .logo-badge {{
    background: #FFFFFF;
    color: {PRIMARY} !important;
    font-weight: 900;
    font-size: 22px;
    width: 46px; height: 46px;
    border-radius: 12px;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 4px 10px rgba(0,0,0,0.18), inset 0 -2px 0 rgba(0,0,0,0.06);
    letter-spacing: -1px;
}}
#cardekho-header h1 {{
    font-weight: 900;
    font-size: 30px;
    margin: 0;
    letter-spacing: -0.8px;
    text-shadow: 0 1px 2px rgba(0,0,0,0.18);
}}
#cardekho-header p {{
    font-size: 13px;
    margin: 2px 0 0 0;
    font-weight: 500;
    opacity: 0.94;
}}
#cardekho-header .tag {{
    background: rgba(255,255,255,0.2);
    border: 1px solid rgba(255,255,255,0.35);
    color: #FFFFFF !important;
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    backdrop-filter: blur(4px);
}}

/* ================== CARD SECTIONS (3D) ================== */
.section-card {{
    background: #FFFFFF !important;
    border: 1px solid {DIVIDER} !important;
    border-radius: 14px !important;
    padding: 16px 18px !important;
    margin-bottom: 12px !important;
    box-shadow:
        0 1px 2px rgba(36, 39, 44, 0.04),
        0 8px 24px -12px rgba(36, 39, 44, 0.10),
        inset 0 1px 0 rgba(255, 255, 255, 1);
    transition: transform 160ms ease, box-shadow 160ms ease;
}}
.section-card:hover {{
    transform: translateY(-1px);
    box-shadow:
        0 2px 4px rgba(36, 39, 44, 0.06),
        0 14px 32px -12px rgba(255, 83, 28, 0.16);
}}

/* ================== LABELS ================== */
label, label span, .gr-form label > span, legend {{
    color: {TEXT_DARK} !important;
    font-weight: 700 !important;
    font-size: 13px !important;
    letter-spacing: 0.1px;
    text-transform: uppercase;
}}

/* ================== TEXT / INPUTS — fix white-on-white ================== */
input, textarea, select {{
    color: {TEXT_DARK} !important;
    background: #FFFFFF !important;
}}
input::placeholder, textarea::placeholder {{
    color: #8A909A !important;
    opacity: 1 !important;
}}

/* Gradio input wrappers */
input[type="text"], input[type="number"], textarea,
.gr-input, .gr-text-input {{
    background: #FFFFFF !important;
    color: {TEXT_DARK} !important;
    border: 1px solid {DIVIDER} !important;
    border-radius: 10px !important;
    box-shadow:
        inset 0 1px 2px rgba(36, 39, 44, 0.05),
        0 1px 0 rgba(255,255,255,0.6) !important;
    transition: border-color 140ms ease, box-shadow 140ms ease;
}}
input[type="text"]:focus, textarea:focus {{
    border-color: {PRIMARY} !important;
    outline: none !important;
    box-shadow:
        inset 0 1px 2px rgba(36, 39, 44, 0.05),
        0 0 0 3px rgba(255, 83, 28, 0.18) !important;
}}

/* ================== DROPDOWN ================== */
.gr-dropdown, div[data-testid="dropdown"], .wrap-inner, .svelte-1gfkn6j, .token {{
    background: #FFFFFF !important;
    color: {TEXT_DARK} !important;
    border-radius: 10px !important;
}}
.gr-dropdown input, div[data-testid="dropdown"] input {{
    color: {TEXT_DARK} !important;
    background: transparent !important;
}}
/* Dropdown option list */
ul.options, .options li, .item, [role="listbox"], [role="option"] {{
    background: #FFFFFF !important;
    color: {TEXT_DARK} !important;
}}
.item:hover, [role="option"]:hover, .options li:hover {{
    background: #FFF4EF !important;
    color: {PRIMARY_DARK} !important;
}}
/* Multi-select chips (selected tokens in dropdown) */
.token, .token-remove, [data-testid="dropdown"] .token {{
    background: #FFF4EF !important;
    color: {PRIMARY_DARK} !important;
    border: 1px solid #FFD3C2 !important;
    border-radius: 999px !important;
    font-weight: 600 !important;
}}

/* ================== CHECKBOX / RADIO PILLS ================== */
.gr-check-radio, .gr-checkbox-group label, .gr-radio label,
fieldset label, [data-testid="checkbox-group"] label, [data-testid="radio"] label {{
    background: #FFFFFF !important;
    color: {TEXT_DARK} !important;
    border: 1.5px solid {DIVIDER} !important;
    border-radius: 999px !important;
    padding: 7px 14px !important;
    margin: 4px 6px 4px 0 !important;
    font-weight: 600 !important;
    box-shadow: 0 1px 2px rgba(36, 39, 44, 0.05), inset 0 1px 0 rgba(255,255,255,0.9);
    cursor: pointer;
    transition: all 140ms ease;
    text-transform: none !important;
    font-size: 13px !important;
    letter-spacing: 0 !important;
}}
.gr-check-radio:hover, .gr-checkbox-group label:hover, .gr-radio label:hover,
fieldset label:hover, [data-testid="checkbox-group"] label:hover, [data-testid="radio"] label:hover {{
    border-color: {PRIMARY} !important;
    color: {PRIMARY_DARK} !important;
    transform: translateY(-1px);
    box-shadow: 0 4px 10px rgba(255, 83, 28, 0.18);
}}
/* Selected state — fill the whole pill with CarDekho orange so it's unmistakable */
.gr-check-radio:has(input:checked),
.gr-checkbox-group label:has(input:checked),
.gr-radio label:has(input:checked),
fieldset label:has(input:checked),
[data-testid="checkbox-group"] label:has(input:checked),
[data-testid="radio"] label:has(input:checked),
label.selected, label[aria-checked="true"], label[data-selected="true"] {{
    background: linear-gradient(180deg, #FF724A 0%, {PRIMARY} 55%, {PRIMARY_DARK} 100%) !important;
    border-color: {PRIMARY_DARK} !important;
    color: #FFFFFF !important;
    box-shadow:
        0 1px 0 rgba(255,255,255,0.35) inset,
        0 -2px 0 rgba(0,0,0,0.10) inset,
        0 6px 14px -4px rgba(255, 83, 28, 0.55) !important;
    transform: translateY(-1px);
}}
.gr-check-radio:has(input:checked) *,
.gr-checkbox-group label:has(input:checked) *,
.gr-radio label:has(input:checked) *,
fieldset label:has(input:checked) *,
[data-testid="checkbox-group"] label:has(input:checked) *,
[data-testid="radio"] label:has(input:checked) *,
label.selected *, label[aria-checked="true"] *, label[data-selected="true"] * {{
    color: #FFFFFF !important;
}}

/* Plain text-span fallback for older Gradio markup */
input[type="checkbox"]:checked + span,
input[type="radio"]:checked + span {{
    color: {PRIMARY_DARK} !important;
    font-weight: 700 !important;
}}

/* Keep the native check/radio square visible inside the pill */
input[type="checkbox"], input[type="radio"] {{
    accent-color: #FFFFFF !important;
    width: 16px; height: 16px;
    filter: drop-shadow(0 1px 1px rgba(0,0,0,0.15));
}}
label:has(input:checked) input[type="checkbox"],
label:has(input:checked) input[type="radio"] {{
    accent-color: #FFFFFF !important;
}}

/* ================== SLIDER ================== */
input[type="range"] {{
    -webkit-appearance: none;
    height: 8px;
    background: {DIVIDER};
    border-radius: 999px;
    box-shadow: inset 0 1px 3px rgba(36, 39, 44, 0.12);
}}
input[type="range"]::-webkit-slider-thumb {{
    -webkit-appearance: none;
    appearance: none;
    width: 22px; height: 22px;
    border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, #FF8A63, {PRIMARY} 55%, {PRIMARY_DARK} 100%);
    border: 3px solid #FFFFFF;
    box-shadow:
        0 2px 4px rgba(36, 39, 44, 0.22),
        0 6px 14px rgba(255, 83, 28, 0.38);
    cursor: grab;
    transition: transform 120ms ease;
}}
input[type="range"]::-webkit-slider-thumb:hover {{ transform: scale(1.1); }}
input[type="range"]::-moz-range-thumb {{
    width: 22px; height: 22px;
    border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, #FF8A63, {PRIMARY} 55%, {PRIMARY_DARK} 100%);
    border: 3px solid #FFFFFF;
    box-shadow: 0 2px 4px rgba(36, 39, 44, 0.22), 0 6px 14px rgba(255, 83, 28, 0.38);
}}

/* ================== BUDGET CHIP ================== */
#budget-display {{
    display: inline-block;
    background: linear-gradient(135deg, #FFF4EF 0%, #FFE3D5 100%);
    color: {PRIMARY_DARK} !important;
    border: 1px solid #FFD3C2;
    border-radius: 999px;
    padding: 6px 14px;
    font-weight: 700;
    font-size: 14px;
    box-shadow: inset 0 1px 0 #FFFFFF, 0 2px 6px rgba(255, 83, 28, 0.14);
    margin-top: 6px;
}}

/* ================== CTA BUTTON ================== */
#find-btn {{
    background: linear-gradient(180deg, #FF724A 0%, {PRIMARY} 50%, {PRIMARY_DARK} 100%) !important;
    color: #FFFFFF !important;
    font-weight: 800 !important;
    font-size: 17px !important;
    letter-spacing: 0.3px !important;
    border-radius: 12px !important;
    border: 1px solid #BF3508 !important;
    padding: 14px 18px !important;
    width: 100% !important;
    margin: 14px 0 6px 0 !important;
    cursor: pointer !important;
    box-shadow:
        0 1px 0 rgba(255,255,255,0.4) inset,
        0 -2px 0 rgba(0,0,0,0.12) inset,
        0 10px 22px -6px rgba(255, 83, 28, 0.55),
        0 4px 8px rgba(36, 39, 44, 0.10) !important;
    transition: transform 120ms ease, box-shadow 120ms ease, filter 120ms ease !important;
    text-transform: uppercase !important;
}}
#find-btn * {{ color: #FFFFFF !important; }}
#find-btn:hover {{
    transform: translateY(-1px) !important;
    filter: brightness(1.04);
    box-shadow:
        0 1px 0 rgba(255,255,255,0.45) inset,
        0 -2px 0 rgba(0,0,0,0.14) inset,
        0 14px 28px -6px rgba(255, 83, 28, 0.62),
        0 6px 12px rgba(36, 39, 44, 0.12) !important;
}}
#find-btn:active {{
    transform: translateY(1px) !important;
    box-shadow:
        0 1px 0 rgba(255,255,255,0.3) inset,
        0 -1px 0 rgba(0,0,0,0.14) inset,
        0 4px 10px -4px rgba(255, 83, 28, 0.5) !important;
}}

/* ================== AI SUMMARY ================== */
.ai-summary-wrap {{
    background: #FFFFFF !important;
    border: 1px solid {DIVIDER} !important;
    border-radius: 14px !important;
    padding: 18px 22px !important;
    margin: 14px 0 18px 0 !important;
    box-shadow:
        0 1px 2px rgba(36, 39, 44, 0.04),
        0 8px 24px -12px rgba(36, 39, 44, 0.10);
    border-left: 4px solid {PRIMARY} !important;
}}
.ai-summary-header {{
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 10px;
}}
.ai-badge {{
    background: linear-gradient(135deg, #FF724A, {PRIMARY_DARK});
    color: #FFFFFF !important;
    font-weight: 800;
    font-size: 11px;
    letter-spacing: 0.5px;
    padding: 4px 10px;
    border-radius: 999px;
    text-transform: uppercase;
}}
.ai-summary-title {{
    font-weight: 800;
    font-size: 16px;
    color: {TEXT_DARK} !important;
}}
.summary-text {{
    color: {TEXT_BODY} !important;
    font-size: 14px;
    line-height: 1.65;
    font-weight: 400;
    min-height: 1.65em;
}}
.summary-cursor {{
    display: inline-block;
    color: {PRIMARY};
    font-weight: 900;
    animation: blink 1s step-end infinite;
    margin-left: 1px;
}}
@keyframes blink {{
    0%, 50% {{ opacity: 1; }}
    51%, 100% {{ opacity: 0; }}
}}

/* ================== CARD GRID (3-3-3-1) ================== */
.results-section-title {{
    font-weight: 800;
    font-size: 18px;
    color: {TEXT_DARK} !important;
    margin: 6px 0 12px 4px;
    letter-spacing: -0.2px;
}}
.card-grid {{
    margin-top: 4px;
}}
.card-row {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    margin-bottom: 16px;
}}
.card-row.card-row-center {{
    grid-template-columns: 1fr;
    max-width: calc((100% - 32px) / 3);
    margin-left: auto;
    margin-right: auto;
}}
.car-card {{
    background: #FFFFFF !important;
    border: 1px solid {DIVIDER};
    border-radius: 14px;
    overflow: hidden;
    box-shadow:
        0 1px 2px rgba(36, 39, 44, 0.04),
        0 8px 24px -12px rgba(36, 39, 44, 0.10);
    transition: transform 180ms ease, box-shadow 180ms ease;
    display: flex;
    flex-direction: column;
}}
.car-card:hover {{
    transform: translateY(-3px);
    box-shadow:
        0 4px 8px rgba(36, 39, 44, 0.08),
        0 18px 36px -12px rgba(255, 83, 28, 0.20);
}}
.card-image {{
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 10;
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
}}
.card-badge {{
    position: absolute;
    top: 10px;
    left: 10px;
    background: rgba(36, 39, 44, 0.85);
    color: #FFFFFF !important;
    font-size: 10px;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 999px;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    backdrop-filter: blur(4px);
}}
.card-body {{
    padding: 14px 16px 16px 16px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    flex: 1;
}}
.card-title {{
    font-weight: 800;
    font-size: 15px;
    color: {TEXT_DARK} !important;
    line-height: 1.3;
    min-height: 38px;
}}
.card-tags {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
}}
.tag-chip {{
    background: #FFF4EF;
    color: {PRIMARY_DARK} !important;
    border: 1px solid #FFD3C2;
    border-radius: 999px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 700;
}}
.card-safety {{
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
}}
.card-safety .stars {{
    color: #F5A623;
    font-size: 15px;
    letter-spacing: 1px;
}}
.card-safety .rating-num {{
    color: {TEXT_BODY} !important;
    font-weight: 600;
    font-size: 12px;
}}
.card-price {{
    margin-top: auto;
    border-top: 1px dashed {DIVIDER};
    padding-top: 10px;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
}}
.card-price .price-label {{
    font-size: 11px;
    color: {TEXT_BODY} !important;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.4px;
}}
.card-price .price-value {{
    font-size: 17px;
    font-weight: 800;
    color: {PRIMARY_DARK} !important;
}}
.no-results {{
    background: #FFFFFF;
    border: 1px dashed {DIVIDER};
    border-radius: 14px;
    padding: 40px 20px;
    text-align: center;
    color: {TEXT_BODY} !important;
    font-size: 14px;
}}
.error-box {{
    background: #FFF4EF;
    border: 1px solid #FFD3C2;
    border-left: 4px solid {PRIMARY_DARK};
    border-radius: 12px;
    padding: 14px 18px;
    color: {PRIMARY_DARK} !important;
    font-weight: 600;
    font-size: 14px;
}}

/* ================== NEW SEARCH BUTTON ================== */
#new-search-btn {{
    background: #FFFFFF !important;
    color: {PRIMARY_DARK} !important;
    font-weight: 800 !important;
    font-size: 13px !important;
    letter-spacing: 0.4px !important;
    border-radius: 10px !important;
    border: 1.5px solid {PRIMARY} !important;
    padding: 10px 22px !important;
    margin: 4px 0 12px 0 !important;
    cursor: pointer !important;
    transition: all 140ms ease !important;
    width: auto !important;
    max-width: 200px;
    align-self: flex-start !important;
    text-transform: uppercase !important;
    box-shadow: 0 2px 6px rgba(255, 83, 28, 0.14) !important;
}}
#new-search-btn:hover {{
    background: linear-gradient(180deg, #FF724A 0%, {PRIMARY} 55%, {PRIMARY_DARK} 100%) !important;
    color: #FFFFFF !important;
    transform: translateY(-1px);
    box-shadow: 0 8px 18px -4px rgba(255, 83, 28, 0.45) !important;
}}
#new-search-btn:hover * {{ color: #FFFFFF !important; }}

/* ================== INFO / HELP TEXT ================== */
.gr-info, .info, small, p {{
    color: {TEXT_BODY} !important;
    font-size: 12px !important;
}}

/* Footer de-clutter */
footer {{ display: none !important; }}
"""

THEME = gr.themes.Soft(
    primary_hue=gr.themes.Color(
        c50="#fff3ee", c100="#ffdccb", c200="#ffb898", c300="#ff9465",
        c400="#ff7040", c500=PRIMARY, c600=PRIMARY_DARK, c700="#b82f05",
        c800="#8a2404", c900="#5c1803", c950="#2e0c01",
    ),
    neutral_hue="slate",
    font=[gr.themes.GoogleFont("Inter"), "sans-serif"],
    radius_size=gr.themes.sizes.radius_lg,
).set(
    body_background_fill=BG_PAGE,
    body_text_color=TEXT_DARK,
    block_background_fill="#FFFFFF",
    block_border_width="1px",
    block_border_color=DIVIDER,
    block_radius="14px",
    block_shadow="0 1px 2px rgba(36,39,44,0.04), 0 8px 24px -12px rgba(36,39,44,0.10)",
    input_background_fill="#FFFFFF",
    input_border_color=DIVIDER,
    input_border_color_focus=PRIMARY,
    button_primary_background_fill=PRIMARY,
    button_primary_background_fill_hover=PRIMARY_DARK,
    button_primary_text_color="#FFFFFF",
)


def format_budget(value):
    suffix = "+" if value >= 75 else ""
    return f"₹{int(value)}{suffix} Lakh"


def _format_price(rupees: int) -> str:
    lakh = rupees / 100000
    if lakh >= 100:
        return f"₹{lakh / 100:.2f} Cr"
    return f"₹{lakh:.2f} Lakh"


def _stars(rating: float) -> str:
    full = int(round(rating))
    full = max(0, min(5, full))
    return "★" * full + "☆" * (5 - full)


def _car_card_html(car: dict) -> str:
    title = escape(car.get("model_variant_name", ""))
    body_type = escape(str(car.get("body_type", "")))
    fuel_type = escape(str(car.get("fuel_type", "")))
    mileage = car.get("mileage_kmpl") or 0
    bhp = car.get("power_bhp") or 0
    rating = float(car.get("safety_rating") or 0)
    price = _format_price(int(car.get("ex_showroom_price") or 0))
    img_url = escape(str(car.get("image_url", "")), quote=True)

    # url() layer renders if it loads; falls through to the gradient below if it 404s.
    bg = (
        f"background-image: url(&quot;{img_url}&quot;), "
        f"linear-gradient(135deg, #FFE3D5 0%, #FFD3C2 100%);"
    )
    return f"""
    <div class="car-card">
      <div class="card-image" style="{bg}">
        <div class="card-badge">{body_type}</div>
      </div>
      <div class="card-body">
        <div class="card-title">{title}</div>
        <div class="card-tags">
          <span class="tag-chip">{fuel_type}</span>
          <span class="tag-chip">{mileage} kmpl</span>
          <span class="tag-chip">{bhp} bhp</span>
        </div>
        <div class="card-safety">
          <span class="stars">{_stars(rating)}</span>
          <span class="rating-num">{rating}/5</span>
        </div>
        <div class="card-price">
          <span class="price-label">Ex-Showroom</span>
          <span class="price-value">{price}</span>
        </div>
      </div>
    </div>
    """


def build_cards_html(cars: list) -> str:
    if not cars:
        return (
            '<div class="no-results">No cars match your criteria. '
            "Try widening your budget or relaxing the filters.</div>"
        )
    rows = []
    # First three rows of 3 cards (cars 0-8)
    for i in range(0, min(9, len(cars)), 3):
        row_cards = cars[i:i + 3]
        rows.append(
            '<div class="card-row">' + "".join(_car_card_html(c) for c in row_cards) + "</div>"
        )
    # 10th card centered on its own row
    if len(cars) >= 10:
        rows.append(
            '<div class="card-row card-row-center">' + _car_card_html(cars[9]) + "</div>"
        )
    return '<div class="card-grid">' + "".join(rows) + "</div>"


def _md_to_html(text: str) -> str:
    """Minimal markdown → HTML for streamed Gemini output (handles **bold** and newlines)."""
    safe = escape(text)
    safe = re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", safe)
    safe = safe.replace("\n\n", "<br><br>")
    safe = safe.replace("\n", "<br>")
    return safe


def _summary_html(text: str, with_cursor: bool, *, rendered: bool = True) -> str:
    cursor = '<span class="summary-cursor">▎</span>' if with_cursor else ""
    body = _md_to_html(text) if rendered else escape(text)
    return f"""
    <div class="ai-summary-wrap">
      <div class="ai-summary-header">
        <span class="ai-badge">AI Summary</span>
        <span class="ai-summary-title">Top 3 picks for you</span>
      </div>
      <div class="summary-text">{body}{cursor}</div>
    </div>
    """


def submit(budget, use_case, preference, brand, fuel_type):
    """Hide form → fetch top-10 → render cards → stream Gemini summary → reveal New Search."""
    user_filters = {
        "budget": float(budget),
        "use_case": use_case or [],
        "preference": preference or "Balanced",
        "brand": brand or [],
        "fuel_type": fuel_type or [],
    }

    # Step 1 — hide the form, show the results section with a loading summary
    yield (
        gr.update(visible=False),
        gr.update(visible=True),
        _summary_html("Finding cars that match your needs…", with_cursor=True),
        "",
        gr.update(visible=False),
    )

    # Step 2 — fetch the top-10 cars
    try:
        resp = requests.post(API_URL, json=user_filters, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        cars = data.get("cars", [])
    except requests.exceptions.ConnectionError:
        yield (
            gr.update(visible=False),
            gr.update(visible=True),
            '<div class="error-box">Could not connect to the backend. '
            "Is it running on http://localhost:8000?</div>",
            "",
            gr.update(visible=True),
        )
        return
    except requests.exceptions.Timeout:
        yield (
            gr.update(visible=False),
            gr.update(visible=True),
            '<div class="error-box">Request timed out. Please try again.</div>',
            "",
            gr.update(visible=True),
        )
        return
    except Exception as e:
        yield (
            gr.update(visible=False),
            gr.update(visible=True),
            f'<div class="error-box">Unexpected error: {escape(str(e))}</div>',
            "",
            gr.update(visible=True),
        )
        return

    if not cars:
        yield (
            gr.update(visible=False),
            gr.update(visible=True),
            '<div class="error-box">No cars found in the database.</div>',
            "",
            gr.update(visible=True),
        )
        return

    # Step 3 — render the 10 cards immediately, then say we're picking the top 3
    cards_html = build_cards_html(cars)
    yield (
        gr.update(visible=False),
        gr.update(visible=True),
        _summary_html("Picking the top 3 for you…", with_cursor=True),
        cards_html,
        gr.update(visible=False),
    )

    # Step 4 — stream the Gemini summary chunk-by-chunk
    accumulated = ""
    try:
        with requests.post(
            SUMMARY_URL,
            json={"user_filters": user_filters, "cars": cars},
            stream=True,
            timeout=120,
        ) as r:
            r.raise_for_status()
            for chunk in r.iter_content(chunk_size=None, decode_unicode=True):
                if not chunk:
                    continue
                accumulated += chunk
                yield (
                    gr.update(visible=False),
                    gr.update(visible=True),
                    _summary_html(accumulated, with_cursor=True),
                    cards_html,
                    gr.update(visible=False),
                )
    except Exception as e:
        accumulated = (accumulated + f"\n\n[Streaming error: {e}]").strip()

    # Step 5 — drop the cursor and reveal the New Search button
    yield (
        gr.update(visible=False),
        gr.update(visible=True),
        _summary_html(accumulated, with_cursor=False),
        cards_html,
        gr.update(visible=True),
    )


def reset_form():
    """Bring the form back, clear the results, hide the New Search button again."""
    return (
        gr.update(visible=True),
        gr.update(visible=False),
        "",
        "",
        gr.update(visible=False),
    )


with gr.Blocks(theme=THEME, css=CUSTOM_CSS, title="CarDekho — Find Your Car") as demo:
    gr.HTML(
        """
        <div id="cardekho-header">
            <div class="brand">
                <div class="logo-badge">CD</div>
                <div>
                    <h1>CarDekho</h1>
                    <p>Find your perfect car in seconds</p>
                </div>
            </div>
            <div class="tag">AI Recommendation Engine</div>
        </div>
        """
    )

    # ============== FORM SECTION (visible by default) ==============
    with gr.Column(visible=True) as form_section:
        with gr.Column(elem_classes="section-card"):
            budget = gr.Slider(
                minimum=5, maximum=75, step=1, value=10,
                label="Budget (in Lakhs)",
                info="Drag to set your budget. 75 means ₹75+ Lakh.",
            )
            budget_display = gr.Markdown("<span id='budget-display'>₹10 Lakh</span>")
            budget.change(
                lambda v: f"<span id='budget-display'>{format_budget(v)}</span>",
                inputs=budget, outputs=budget_display,
            )

        with gr.Row():
            with gr.Column(elem_classes="section-card"):
                use_case = gr.CheckboxGroup(choices=USE_CASES, label="Car Use Case")
            with gr.Column(elem_classes="section-card"):
                preference = gr.Radio(choices=PREFERENCES, label="Preference", value="Balanced")

        with gr.Row():
            with gr.Column(elem_classes="section-card"):
                brand = gr.Dropdown(choices=BRANDS, label="Preferred Brand (optional)", multiselect=True)
            with gr.Column(elem_classes="section-card"):
                fuel_type = gr.CheckboxGroup(choices=FUEL_TYPES, label="Fuel Type (optional)")

        submit_btn = gr.Button("Find My Car", elem_id="find-btn")

    # ============== RESULTS SECTION (hidden until submit) ==============
    with gr.Column(visible=False) as results_section:
        with gr.Row():
            new_search_btn = gr.Button("← New Search", elem_id="new-search-btn", visible=False)
        ai_summary = gr.HTML(value="")
        cards_display = gr.HTML(value="")

    submit_btn.click(
        fn=submit,
        inputs=[budget, use_case, preference, brand, fuel_type],
        outputs=[form_section, results_section, ai_summary, cards_display, new_search_btn],
        show_progress="hidden",
    )

    new_search_btn.click(
        fn=reset_form,
        inputs=None,
        outputs=[form_section, results_section, ai_summary, cards_display, new_search_btn],
    )


if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)
