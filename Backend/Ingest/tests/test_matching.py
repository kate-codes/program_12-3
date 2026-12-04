from matching import (
    address_similarity,
    distance_score,
    find_best_match,
    haversine_meters,
    merge_score,
    structural_similarity,
)

A1 = {
    "address": "123 Main St, Apt 4B",
    "latitude": 38.7893,
    "longitude": -77.1873,
    "bedrooms": 2,
    "bathrooms": 1.5,
    "sqft": 980,
}
B7 = {
    "address": "123 Main Street, Unit 4B",
    "latitude": 38.7893,
    "longitude": -77.1873,
    "bedrooms": 2,
    "bathrooms": 1.5,
    "sqft": 980,
}
UNRELATED = {
    "address": "900 Far Away Blvd",
    "latitude": 40.0,
    "longitude": -75.0,
    "bedrooms": 4,
    "bathrooms": 3.0,
    "sqft": 2500,
}


def test_haversine_zero_distance_for_identical_points():
    assert haversine_meters(38.7893, -77.1873, 38.7893, -77.1873) == 0.0


def test_haversine_known_distance_is_reasonable():
    # Roughly 1 degree of latitude ~= 111km.
    meters = haversine_meters(0.0, 0.0, 1.0, 0.0)
    assert 110_000 < meters < 112_000


def test_distance_score_full_credit_within_near_bound():
    assert distance_score(0) == 1.0
    assert distance_score(50) == 1.0


def test_distance_score_zero_beyond_far_bound():
    assert distance_score(100) == 0.0
    assert distance_score(1000) == 0.0


def test_distance_score_linear_falloff_between_bounds():
    assert distance_score(75) == 0.5


def test_address_similarity_matches_normalized_forms():
    assert address_similarity(A1["address"], B7["address"]) == 1.0


def test_structural_similarity_identical_is_one():
    assert structural_similarity(A1, B7) == 1.0


def test_structural_similarity_all_different_is_zero():
    # UNRELATED differs from A1 on every structural attribute.
    assert structural_similarity(A1, UNRELATED) == 0.0


def test_structural_similarity_partial_overlap():
    same_beds_different_bath = {**UNRELATED, "bedrooms": A1["bedrooms"]}
    score = structural_similarity(A1, same_beds_different_bath)
    assert 0.0 < score < 1.0


def test_merge_score_for_a1_b7_clears_the_merge_threshold():
    from matching import MERGE_THRESHOLD

    assert merge_score(A1, B7) >= MERGE_THRESHOLD


def test_merge_score_for_unrelated_properties_is_low():
    from matching import MERGE_THRESHOLD

    assert merge_score(A1, UNRELATED) < MERGE_THRESHOLD


def test_find_best_match_picks_the_closest_candidate():
    best, score = find_best_match([UNRELATED, B7], A1)
    assert best is B7
    assert score > 0.9


def test_find_best_match_returns_none_for_no_candidates():
    best, score = find_best_match([], A1)
    assert best is None
    assert score == 0.0
