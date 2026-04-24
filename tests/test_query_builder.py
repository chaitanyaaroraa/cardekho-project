"""Unit tests for backend._build_query.

We poke at the SQL-composition logic directly (without hitting the DB) — the
interesting behavior is filter composition, param ordering, and the budget
sentinel. Integration with SQLite is covered in test_recommend_api.py.
"""

import pytest


def _build(backend_module, **kwargs):
    """Helper: build a RecommendRequest and return (sql, params)."""
    payload = backend_module.RecommendRequest(**kwargs)
    return backend_module._build_query(payload)


def test_empty_payload_produces_no_where_clause(backend_module):
    sql, params = _build(backend_module, budget=75)  # 75 = no budget cap
    assert "WHERE" not in sql
    # Default preference "Balanced" injects the budget into ORDER BY
    assert len(params) == 1
    assert params[0] == int(75 * 100000)


def test_budget_sentinel_at_75_drops_price_filter(backend_module):
    sql, _ = _build(backend_module, budget=75)
    # `ex_showroom_price` still appears in the SELECT list — we care about
    # the WHERE clause specifically.
    assert "ex_showroom_price <=" not in sql


def test_budget_below_75_adds_price_filter(backend_module):
    sql, params = _build(backend_module, budget=10)
    assert "ex_showroom_price <= ?" in sql
    # First param is the budget in rupees (10 × 100000)
    assert params[0] == 1000000


def test_fuel_type_filter_uses_in_clause(backend_module):
    sql, params = _build(
        backend_module, budget=75, fuel_type=["Petrol", "Hybrid"]
    )
    assert "fuel_type IN (?,?)" in sql
    assert "Petrol" in params and "Hybrid" in params


def test_use_case_filter_uses_like_or(backend_module):
    sql, params = _build(
        backend_module, budget=75, use_case=["City", "Highway"]
    )
    # LIKE pattern is wrapped with %...%
    assert "use_cases LIKE ?" in sql
    assert "%City%" in params
    assert "%Highway%" in params


def test_brand_filter_strips_no_preference(backend_module):
    _, params = _build(
        backend_module, budget=75, brand=["Tata", "No Preference"]
    )
    # "No Preference" should not appear in the params
    assert "Tata%" in params
    assert "No Preference%" not in params
    assert "No Preference" not in params


def test_brand_only_no_preference_yields_no_brand_clause(backend_module):
    sql, _ = _build(backend_module, budget=75, brand=["No Preference"])
    assert "model_name LIKE" not in sql


@pytest.mark.parametrize(
    "preference, expected_order_sql",
    [
        ("Mileage", "mileage_kmpl DESC"),
        ("Performance", "power_bhp DESC"),
        ("Balanced", "safety_rating DESC"),
        ("", "safety_rating DESC"),  # fallback
        ("Nonsense", "safety_rating DESC"),  # unknown fallback
    ],
)
def test_preference_drives_order_by(backend_module, preference, expected_order_sql):
    sql, _ = _build(backend_module, budget=75, preference=preference)
    assert expected_order_sql in sql


def test_balanced_preference_appends_budget_to_params(backend_module):
    sql, params = _build(backend_module, budget=15, preference="Balanced")
    assert "ABS(ex_showroom_price - ?)" in sql
    # Budget appears twice: once for the <= filter, once for ABS ordering
    assert params[0] == 1500000  # where-clause budget
    assert params[-1] == 1500000  # order-by budget (last param)


def test_mileage_preference_does_not_inject_budget_into_order_params(backend_module):
    sql, params = _build(backend_module, budget=15, preference="Mileage")
    assert "ABS" not in sql
    # Only the budget in the WHERE clause — no extra ORDER BY param
    assert len(params) == 1


def test_drop_flags_skip_their_filters(backend_module):
    payload = backend_module.RecommendRequest(
        budget=10,
        use_case=["City"],
        brand=["Tata"],
        fuel_type=["Petrol"],
    )
    sql, _ = backend_module._build_query(
        payload,
        drop_brand=True,
        drop_fuel=True,
        drop_use_case=True,
    )
    assert "model_name LIKE" not in sql
    assert "fuel_type IN" not in sql
    assert "use_cases LIKE" not in sql
    # Budget is still enforced
    assert "ex_showroom_price <= ?" in sql


def test_drop_budget_skips_price_filter_even_below_75(backend_module):
    payload = backend_module.RecommendRequest(budget=5)
    sql, _ = backend_module._build_query(payload, drop_budget=True)
    assert "ex_showroom_price <=" not in sql


def test_budget_multiplier_widens_price_filter(backend_module):
    payload = backend_module.RecommendRequest(budget=10)
    sql, params = backend_module._build_query(payload, budget_multiplier=1.5)
    # 10 × 1.5 = 15 → first param should be 15L in rupees
    assert "ex_showroom_price <= ?" in sql
    assert params[0] == 1500000


def test_budget_multiplier_can_push_budget_past_sentinel(backend_module):
    # 50 × 1.5 = 75 → should drop the price filter (75 is the sentinel)
    payload = backend_module.RecommendRequest(budget=50)
    sql, _ = backend_module._build_query(payload, budget_multiplier=1.5)
    assert "ex_showroom_price <=" not in sql


def test_sql_always_has_limit_10(backend_module):
    sql, _ = _build(backend_module, budget=75)
    assert "LIMIT 10" in sql


def test_user_input_never_string_interpolated(backend_module):
    """A brand name with a quote should end up in params, not the SQL string.

    Trust that parameterized queries protect against SQL injection — but verify
    the composition path doesn't accidentally f-string user-supplied values.
    """
    payload = backend_module.RecommendRequest(
        budget=75, brand=["O'Brien Motors"]
    )
    sql, params = backend_module._build_query(payload)
    assert "O'Brien" not in sql  # must not be in the SQL template
    assert "O'Brien Motors%" in params  # must be a bound parameter
