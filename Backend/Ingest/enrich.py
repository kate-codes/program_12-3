"""Attribute extraction from free-text `description`, per the root
README: "Parse description using deterministic rules first (e.g.,
regex/keyword classifiers for pet rules and garage/pool/transit
mentions)." Order matters for pet policy: negation ("no pets...") is
checked before "allowed"/"friendly", or "no pets allowed" would
misclassify as allowed.
"""

from __future__ import annotations

_NOT_ALLOWED_MARKERS = ("no pet",)
_RESTRICTED_MARKERS = ("restriction", "restrictions apply")
_ALLOWED_MARKERS = ("pet friendly", "pets allowed", "pet allowed")

_AMENITY_KEYWORDS = {
    "garage": "garage",
    "pool": "pool",
    "cul-de-sac": "cul_de_sac",
    "metro": "transit",
    "transit": "transit",
}


def extract_pet_policy(description: str) -> str | None:
    text = description.lower()
    if any(marker in text for marker in _NOT_ALLOWED_MARKERS):
        return "not_allowed"
    if "pet" in text and any(marker in text for marker in _RESTRICTED_MARKERS):
        return "restricted"
    if any(marker in text for marker in _ALLOWED_MARKERS):
        return "allowed"
    return None


def extract_amenities(description: str) -> list[str]:
    text = description.lower()
    found = {label for keyword, label in _AMENITY_KEYWORDS.items() if keyword in text}
    return sorted(found)
