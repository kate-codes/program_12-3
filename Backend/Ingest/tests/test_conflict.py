from conflict import pick_recency_winner, resolve_structural_field, trust_score


def test_pick_recency_winner_picks_newest_listed_date():
    records = [
        {"source": "MLS_B", "listedDate": "2026-08-27", "price": 452_000, "description": "b", "status": "active"},
        {"source": "MLS_A", "listedDate": "2026-09-02", "price": 455_000, "description": "a", "status": "pending"},
    ]
    winner = pick_recency_winner(records)
    assert winner["source"] == "MLS_A"
    assert winner["price"] == 455_000


def test_trust_score_uses_field_specific_override():
    table = {("MLS_A", None): 0.6, ("MLS_A", "zip"): 0.9}
    assert trust_score("MLS_A", "zip", table) == 0.9
    assert trust_score("MLS_A", "bedrooms", table) == 0.6


def test_trust_score_falls_back_to_baseline_for_unknown_source():
    assert trust_score("MLS_Z", "zip", {}) == 0.5


def test_resolve_structural_field_no_conflict_when_values_agree():
    value, resolved = resolve_structural_field("bedrooms", {"MLS_A": 2, "MLS_B": 2})
    assert (value, resolved) == (2, True)


def test_resolve_structural_field_clear_trust_winner():
    # Default table: MLS_A's zip trust (0.7) beats MLS_B's (0.5).
    value, resolved = resolve_structural_field("zip", {"MLS_A": "22150", "MLS_B": "22151"})
    assert (value, resolved) == ("22150", True)


def test_resolve_structural_field_tie_is_unresolved():
    table = {("MLS_A", None): 0.6, ("MLS_B", None): 0.6}
    value, resolved = resolve_structural_field("bedrooms", {"MLS_A": 2, "MLS_B": 3}, table)
    assert resolved is False
    assert value is None
