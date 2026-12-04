"""Field refresh rules for a canonical property once two+ raw_listings
are linked to it, per the root README's Matching & Merge Rules:

- Mutable/lifecycle fields (price, description, status): the newest
  `listedDate` among linked sources just wins, no conflict, no review.
  Deliberately `listedDate` (the feed's self-reported recency), not
  `last_seen_at` (our ingestion timestamp) -- a slow-polling feed
  re-ingesting an unchanged payload could otherwise "win" purely from
  poll timing.
- Structural/identity fields (zip, address, bedrooms, bathrooms, sqft,
  coordinates): recency is a coin flip dressed up as a timestamp here --
  a mismatch is more likely a data error than a real change. Resolve via
  `source_trust` instead: clear winner auto-resolves, a tie flags the
  field for review instead of silently picking one at random (the
  `field_conflicts` table that review would land in is explicit future
  work per the README, not built here -- a tie just means this function
  declines to resolve the field, leaving the canonical property's
  existing value as-is).
"""

from __future__ import annotations

MUTABLE_FIELDS = ("price", "description", "status")
STRUCTURAL_FIELDS = ("zip", "address", "bedrooms", "bathrooms", "sqft", "latitude", "longitude")

# Static placeholder weights -- the README calls this "seeded statically
# ... for the initial build," with learning the natural evolution once
# there's HITL resolution history to learn from (Future Work). `None` as
# the field_name is the source-level default fallback.
DEFAULT_SOURCE_TRUST: dict[tuple[str, str | None], float] = {
    ("MLS_A", None): 0.6,
    ("MLS_B", None): 0.6,
    ("MLS_A", "zip"): 0.7,
    ("MLS_B", "zip"): 0.5,
}


def trust_score(source: str, field_name: str, trust_table: dict[tuple[str, str | None], float]) -> float:
    if (source, field_name) in trust_table:
        return trust_table[(source, field_name)]
    return trust_table.get((source, None), 0.5)


def pick_recency_winner(linked_records: list[dict]) -> dict:
    """`linked_records`: raw listings linked to one canonical property,
    each with a `listedDate` (ISO `YYYY-MM-DD`, so lexicographic string
    comparison already sorts correctly -- no need to parse to `date`).
    """
    return max(linked_records, key=lambda record: record["listedDate"])


def resolve_structural_field(
    field_name: str,
    values_by_source: dict[str, object],
    trust_table: dict[tuple[str, str | None], float] = DEFAULT_SOURCE_TRUST,
) -> tuple[object | None, bool]:
    """Returns (winning_value, resolved). `resolved=False` means a tie --
    the field is left unresolved (see module docstring) rather than
    guessed at.
    """
    distinct_values = set(values_by_source.values())
    if len(distinct_values) <= 1:
        return next(iter(distinct_values), None), True

    scored = [
        (value, trust_score(source, field_name, trust_table)) for source, value in values_by_source.items()
    ]
    max_trust = max(score for _, score in scored)
    winners = {value for value, score in scored if score == max_trust}
    if len(winners) == 1:
        return next(iter(winners)), True
    return None, False
