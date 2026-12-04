"""Relevance scoring, per the root README:

    relevance_score = (0.7 x price_proximity) + (0.3 x recency_score)

Pure functions, no DB/FastAPI imports -- deliberately testable without a
database.
"""

from __future__ import annotations

from datetime import date

PRICE_WEIGHT = 0.7
RECENCY_WEIGHT = 0.3
RECENCY_WINDOW_DAYS = 90


def price_proximity(price: float, target_budget: float) -> float:
    """1.0 at an exact match, 0.0 once off by `target_budget` or more.

    Guard: a zero target_budget would divide by zero -- treat it as full
    mismatch instead, per the README's explicit callout.
    """
    if target_budget == 0:
        return 0.0
    return max(0.0, 1.0 - abs(price - target_budget) / target_budget)


def recency_score(listed_date: date, today: date) -> float:
    """1.0 for a listing dated today, decaying linearly to 0 over 90 days.

    Future-dated listings floor at 0 days since listed (today - listed),
    not a negative "bonus" above 1.0.
    """
    days_since_listed = max(0, (today - listed_date).days)
    return max(0.0, 1.0 - days_since_listed / RECENCY_WINDOW_DAYS)


def resolve_target_budget(
    target_budget: float | None,
    min_price: float | None,
    max_price: float | None,
) -> float | None:
    """The user-supplied `targetBudget`, or a derived fallback.

    Returns `None` when there's no basis for one at all (not provided,
    and no min/max price filters to take a midpoint from) -- the caller
    is expected to drop the price term and renormalize in that case,
    rather than silently scoring against a zeroed-out price term.
    """
    if target_budget is not None:
        return target_budget
    if min_price is not None and max_price is not None:
        return (min_price + max_price) / 2
    return None


def relevance_score(
    *,
    price: float,
    listed_date: date,
    target_budget: float | None,
    today: date,
) -> float:
    recency = recency_score(listed_date, today)
    if target_budget is None:
        return recency
    proximity = price_proximity(price, target_budget)
    return PRICE_WEIGHT * proximity + RECENCY_WEIGHT * recency
