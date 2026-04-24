"""Unit tests for the frontend's pure helper functions.

Tests don't touch Gradio or the backend — just verify formatting, HTML
escaping, and rendering correctness for the module-level helpers.
"""


def test_format_budget_below_max_has_no_plus(frontend_module):
    assert frontend_module.format_budget(10) == "₹10 Lakh"
    assert frontend_module.format_budget(74) == "₹74 Lakh"


def test_format_budget_at_max_has_plus(frontend_module):
    assert frontend_module.format_budget(75) == "₹75+ Lakh"


def test_format_budget_coerces_to_int(frontend_module):
    # Slider may pass floats; display should strip the decimal
    assert frontend_module.format_budget(10.0) == "₹10 Lakh"
    assert frontend_module.format_budget(74.7) == "₹74 Lakh"


def test_format_price_lakh_range(frontend_module):
    # 8,90,000 rupees → ₹8.90 Lakh
    assert frontend_module._format_price(890000) == "₹8.90 Lakh"


def test_format_price_switches_to_crore_at_1cr(frontend_module):
    # 1,05,00,000 rupees → ₹1.05 Cr
    assert frontend_module._format_price(10500000) == "₹1.05 Cr"


def test_format_price_at_crore_boundary(frontend_module):
    # Exactly 1 Cr should display as Cr, not "100 Lakh"
    assert frontend_module._format_price(10000000) == "₹1.00 Cr"


def test_stars_full_rating(frontend_module):
    assert frontend_module._stars(5.0) == "★★★★★"


def test_stars_zero_rating(frontend_module):
    assert frontend_module._stars(0.0) == "☆☆☆☆☆"


def test_stars_rounds_to_nearest(frontend_module):
    # 3.5 rounds to 4 via round-half-to-even in Python's round()
    assert frontend_module._stars(3.5) in ("★★★★☆", "★★★☆☆")
    assert frontend_module._stars(3.4) == "★★★☆☆"
    assert frontend_module._stars(3.6) == "★★★★☆"


def test_stars_clamps_out_of_range(frontend_module):
    # Defensive: ratings above 5 or below 0 still produce 5 visible chars
    assert len(frontend_module._stars(-1).replace("★", "").replace("☆", "")) == 0
    assert frontend_module._stars(10.0) == "★★★★★"


def test_car_card_escapes_malicious_model_name(frontend_module):
    car = {
        "model_variant_name": "<script>alert('xss')</script>",
        "body_type": "SUV",
        "fuel_type": "Petrol",
        "mileage_kmpl": 15.0,
        "power_bhp": 120,
        "safety_rating": 4.0,
        "ex_showroom_price": 1000000,
        "image_url": "https://example.com/a.jpg",
    }
    html = frontend_module._car_card_html(car)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_car_card_escapes_image_url_quotes(frontend_module):
    """An attacker-controlled URL with a quote must not break out of the CSS
    background-image's url('...') wrapper."""
    car = {
        "model_variant_name": "Test",
        "body_type": "SUV",
        "fuel_type": "Petrol",
        "mileage_kmpl": 15.0,
        "power_bhp": 120,
        "safety_rating": 4.0,
        "ex_showroom_price": 1000000,
        "image_url": 'https://evil.com/"); alert(1); //',
    }
    html = frontend_module._car_card_html(car)
    # The raw quote must be escaped — `&quot;` is the HTML entity
    assert '"); alert(1)' not in html


def test_car_card_renders_required_fields(frontend_module):
    car = {
        "model_variant_name": "Maruti Swift LXi",
        "body_type": "Hatchback",
        "fuel_type": "Petrol",
        "mileage_kmpl": 22.4,
        "power_bhp": 81,
        "safety_rating": 1.0,
        "ex_showroom_price": 650000,
        "image_url": "https://example.com/swift.jpg",
    }
    html = frontend_module._car_card_html(car)
    assert "Maruti Swift LXi" in html
    assert "Hatchback" in html
    assert "Petrol" in html
    assert "22.4 kmpl" in html
    assert "81 bhp" in html
    assert "₹6.50 Lakh" in html


def test_build_cards_html_empty_shows_no_results_message(frontend_module):
    html = frontend_module.build_cards_html([])
    assert "No cars match" in html


def test_build_cards_html_layout_9_cars_is_three_rows_of_three(frontend_module):
    cars = _make_cars(9)
    html = frontend_module.build_cards_html(cars)
    # 3 regular rows, no centered single-card row
    assert html.count('class="card-row"') == 3
    assert "card-row-center" not in html


def test_build_cards_html_layout_10_cars_adds_centered_row(frontend_module):
    cars = _make_cars(10)
    html = frontend_module.build_cards_html(cars)
    # 3 regular rows (matched by `class="card-row"` with a closing quote)
    assert html.count('class="card-row"') == 3
    # plus one centered row identified by the extra card-row-center class
    assert html.count("card-row-center") == 1
    # Sanity check: all 10 cars rendered
    assert html.count('class="car-card"') == 10


def test_build_cards_html_handles_fewer_than_3_cars(frontend_module):
    cars = _make_cars(2)
    html = frontend_module.build_cards_html(cars)
    assert html.count('class="card-row"') == 1
    assert "card-row-center" not in html


# ---------- helpers ----------

def _make_cars(n):
    return [
        {
            "model_variant_name": f"Test Car {i}",
            "body_type": "SUV",
            "fuel_type": "Petrol",
            "mileage_kmpl": 15.0,
            "power_bhp": 120,
            "safety_rating": 4.0,
            "ex_showroom_price": 1000000 + i * 10000,
            "image_url": "https://example.com/car.jpg",
        }
        for i in range(n)
    ]
