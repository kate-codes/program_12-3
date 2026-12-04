"""Pet-policy classification from free-text `description`.

The prototype's `listings` table has no structured `pet_policy` column
(that's an Ingest/canonical_properties concern per the README) -- the
`petPolicy` filter works by classifying `description` on the fly instead.
Order matters: check negation ("no pets...") before the "allowed"/
"friendly" keywords, or "no pets allowed" would misclassify as allowed.
"""

from __future__ import annotations

_NOT_ALLOWED_MARKERS = ("no pet",)
_RESTRICTED_MARKERS = ("restriction", "restrictions apply")
_ALLOWED_MARKERS = ("pet friendly", "pets allowed", "pet allowed")


def classify_pet_policy(description: str) -> str | None:
    text = description.lower()
    if any(marker in text for marker in _NOT_ALLOWED_MARKERS):
        return "not_allowed"
    if "pet" in text and any(marker in text for marker in _RESTRICTED_MARKERS):
        return "restricted"
    if any(marker in text for marker in _ALLOWED_MARKERS):
        return "allowed"
    return None
