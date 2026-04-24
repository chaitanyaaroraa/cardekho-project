"""Integration tests for POST /recommend via FastAPI TestClient.

These exercise the full pipeline: Pydantic validation → _build_query →
SQLite query → filter-relaxation chain → response shape.

The real data/cars.csv is loaded, so assertions stay general (no hardcoded
row IDs) to survive catalogue edits.
"""

import pytest


def test_post_recommend_returns_200_with_default_shape(client):
    resp = client.post("/recommend", json={"budget": 75})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "count" in body
    assert "match_quality" in body
    assert isinstance(body["cars"], list)


def test_missing_budget_returns_422(client):
    resp = client.post("/recommend", json={})
    assert resp.status_code == 422


def test_budget_filter_is_respected(client):
    resp = client.post("/recommend", json={"budget": 8})
    assert resp.status_code == 200
    cars = resp.json()["cars"]
    # All returned cars must be under ₹8 Lakh ex-showroom (unless relaxed)
    if resp.json()["match_quality"] == "exact":
        for car in cars:
            assert car["ex_showroom_price"] <= 800000


def test_brand_filter_is_respected(client):
    resp = client.post(
        "/recommend", json={"budget": 75, "brand": ["Tata"]}
    )
    body = resp.json()
    if body["match_quality"] == "exact":
        for car in body["cars"]:
            assert car["model_name"].startswith("Tata")


def test_fuel_type_filter_is_respected(client):
    resp = client.post(
        "/recommend",
        json={"budget": 75, "fuel_type": ["Electric"]},
    )
    body = resp.json()
    if body["match_quality"] == "exact":
        assert body["count"] > 0
        for car in body["cars"]:
            assert car["fuel_type"] == "Electric"


def test_no_preference_brand_doesnt_constrain_results(client):
    """Sending brand=['No Preference'] should behave like no brand filter."""
    resp_no_pref = client.post(
        "/recommend", json={"budget": 75, "brand": ["No Preference"]}
    )
    resp_no_brand = client.post("/recommend", json={"budget": 75})
    assert resp_no_pref.json()["count"] == resp_no_brand.json()["count"]


def test_mileage_preference_orders_by_mileage_desc(client):
    resp = client.post(
        "/recommend", json={"budget": 75, "preference": "Mileage"}
    )
    cars = resp.json()["cars"]
    assert len(cars) >= 2
    for a, b in zip(cars, cars[1:]):
        assert a["mileage_kmpl"] >= b["mileage_kmpl"]


def test_performance_preference_orders_by_bhp_desc(client):
    resp = client.post(
        "/recommend", json={"budget": 75, "preference": "Performance"}
    )
    cars = resp.json()["cars"]
    assert len(cars) >= 2
    for a, b in zip(cars, cars[1:]):
        assert a["power_bhp"] >= b["power_bhp"]


def test_impossible_strict_query_falls_through_relaxation_chain(client):
    """Kia + Electric + under ₹5 Lakh has zero exact matches.

    The backend must relax filters and still return cars.
    """
    resp = client.post(
        "/recommend",
        json={
            "budget": 5,
            "brand": ["Kia"],
            "fuel_type": ["Electric"],
            "use_case": ["Off-road"],
        },
    )
    body = resp.json()
    assert body["status"] == "ok"
    assert body["match_quality"] != "exact"
    assert body["count"] > 0  # relaxation should recover cars


def test_response_cars_have_expected_fields(client):
    resp = client.post("/recommend", json={"budget": 75})
    cars = resp.json()["cars"]
    assert len(cars) > 0
    expected_fields = {
        "id", "model_name", "variant_name", "model_variant_name",
        "body_type", "fuel_type", "mileage_kmpl", "power_bhp",
        "safety_rating", "ex_showroom_price", "on_road_price",
        "image_url", "specs", "features",
    }
    assert expected_fields.issubset(cars[0].keys())


def test_limit_caps_at_10(client):
    resp = client.post("/recommend", json={"budget": 75})
    assert resp.json()["count"] <= 10


@pytest.mark.parametrize("pref", ["Mileage", "Performance", "Balanced"])
def test_all_valid_preferences_return_results(client, pref):
    resp = client.post(
        "/recommend", json={"budget": 75, "preference": pref}
    )
    assert resp.status_code == 200
    assert resp.json()["count"] > 0


def test_multi_brand_multi_fuel_combination(client):
    resp = client.post(
        "/recommend",
        json={
            "budget": 30,
            "brand": ["Hyundai", "Tata"],
            "fuel_type": ["Petrol", "Diesel"],
        },
    )
    body = resp.json()
    if body["match_quality"] == "exact":
        for car in body["cars"]:
            assert car["model_name"].startswith(("Hyundai", "Tata"))
            assert car["fuel_type"] in ("Petrol", "Diesel")
            assert car["ex_showroom_price"] <= 3000000
