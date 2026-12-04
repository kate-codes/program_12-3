"""Merge scoring for candidate (raw_listing, canonical_property) pairs.

Per the root README: "compute a merge score for candidate pairs using
normalized address similarity, Haversine/PostGIS distance (e.g., within
50-100 meters), and structural parity (bedrooms, bathrooms, sqft)."

The README doesn't hand down exact weights/threshold for this score (it
does for the API's relevance_score, just not this one) -- ADDRESS_WEIGHT/
DISTANCE_WEIGHT/STRUCTURAL_WEIGHT/MERGE_THRESHOLD below are this
implementation's judgment call, picked so the README's own documented
duplicate pairs (A1/B7, A2/B8, A3/B9, A5/B11) clear the threshold --
see tests/test_matching.py and tests/test_pipeline.py, which check that
directly against the real sample_listings.json fixture. Revisit once
there's real merge/reject history to tune against, same "static now,
learn later" posture as source_trust.
"""

from __future__ import annotations

import math
from difflib import SequenceMatcher

from normalize import normalize_address

EARTH_RADIUS_METERS = 6_371_000.0

ADDRESS_WEIGHT = 0.5
DISTANCE_WEIGHT = 0.3
STRUCTURAL_WEIGHT = 0.2

# README: "within 50-100 meters" -- full credit inside the tight bound,
# linear falloff to zero at the loose one.
DISTANCE_NEAR_METERS = 50.0
DISTANCE_FAR_METERS = 100.0

# sqft rarely matches to the square foot across two independently-entered
# feeds even for the same unit; treat anything within 5% as "the same".
SQFT_TOLERANCE_FRACTION = 0.05

MERGE_THRESHOLD = 0.75


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(a))


def address_similarity(address_a: str, address_b: str) -> float:
    a = normalize_address(address_a).lower()
    b = normalize_address(address_b).lower()
    return SequenceMatcher(None, a, b).ratio()


def distance_score(meters: float) -> float:
    if meters <= DISTANCE_NEAR_METERS:
        return 1.0
    if meters >= DISTANCE_FAR_METERS:
        return 0.0
    return 1.0 - (meters - DISTANCE_NEAR_METERS) / (DISTANCE_FAR_METERS - DISTANCE_NEAR_METERS)


def structural_similarity(a: dict, b: dict) -> float:
    checks = [
        a["bedrooms"] == b["bedrooms"],
        a["bathrooms"] == b["bathrooms"],
    ]
    larger_sqft = max(a["sqft"], b["sqft"], 1)
    checks.append(abs(a["sqft"] - b["sqft"]) / larger_sqft <= SQFT_TOLERANCE_FRACTION)
    return sum(checks) / len(checks)


def merge_score(candidate: dict, new_listing: dict) -> float:
    """Both args are plain dicts with address/latitude/longitude/bedrooms/
    bathrooms/sqft keys -- a canonical_properties row and an incoming raw
    listing, or two raw listings when there's no canonical property yet.
    """
    addr_score = address_similarity(candidate["address"], new_listing["address"])
    distance = haversine_meters(
        candidate["latitude"], candidate["longitude"], new_listing["latitude"], new_listing["longitude"]
    )
    struct_score = structural_similarity(candidate, new_listing)
    return (
        ADDRESS_WEIGHT * addr_score
        + DISTANCE_WEIGHT * distance_score(distance)
        + STRUCTURAL_WEIGHT * struct_score
    )


def find_best_match(candidates: list[dict], new_listing: dict) -> tuple[dict | None, float]:
    """Pure decision logic: which of `candidates` (already tenant-scoped
    by the caller -- see pipeline.py) is `new_listing` most likely the
    same property as, and how confident is that. Returns (None, 0.0)
    when `candidates` is empty.
    """
    best_candidate: dict | None = None
    best_score = 0.0
    for candidate in candidates:
        score = merge_score(candidate, new_listing)
        if score > best_score:
            best_candidate, best_score = candidate, score
    return best_candidate, best_score
