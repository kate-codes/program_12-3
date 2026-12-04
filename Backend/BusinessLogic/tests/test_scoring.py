from datetime import date

from app.scoring import price_proximity, recency_score, relevance_score, resolve_target_budget


def test_price_proximity_exact_match_is_one():
    assert price_proximity(450_000, 450_000) == 1.0


def test_price_proximity_zeroes_out_at_full_budget_distance():
    assert price_proximity(0, 450_000) == 0.0
    assert price_proximity(900_000, 450_000) == 0.0


def test_price_proximity_guards_zero_target_budget():
    assert price_proximity(100, 0) == 0.0


def test_recency_score_today_is_one():
    today = date(2026, 8, 29)
    assert recency_score(today, today) == 1.0


def test_recency_score_decays_to_zero_at_90_days():
    today = date(2026, 11, 27)  # 90 days after 2026-08-29
    assert recency_score(date(2026, 8, 29), today) == 0.0


def test_recency_score_floors_future_dates_at_zero_days():
    today = date(2026, 8, 29)
    future = date(2026, 9, 10)
    assert recency_score(future, today) == 1.0


def test_resolve_target_budget_prefers_explicit_value():
    assert resolve_target_budget(500_000, 100_000, 900_000) == 500_000


def test_resolve_target_budget_falls_back_to_price_filter_midpoint():
    assert resolve_target_budget(None, 300_000, 500_000) == 400_000


def test_resolve_target_budget_is_none_without_any_basis():
    assert resolve_target_budget(None, None, None) is None


def test_relevance_score_renormalizes_to_pure_recency_without_a_budget():
    today = date(2026, 8, 29)
    score = relevance_score(price=999_999_999, listed_date=today, target_budget=None, today=today)
    assert score == 1.0  # not 0.3 x recency against a silently-zeroed price term


def test_relevance_score_blends_price_and_recency_with_a_budget():
    today = date(2026, 8, 29)
    score = relevance_score(price=450_000, listed_date=today, target_budget=450_000, today=today)
    assert score == 1.0  # exact price match + listed today
