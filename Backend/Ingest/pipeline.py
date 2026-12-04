"""Per-record ingestion: upsert raw_listings, decide merge-vs-new against
existing canonical_properties for the same tenant, apply recency refresh
and structural-field conflict resolution, write property_source_links.

The decision logic (matching.find_best_match, conflict.*) is pure and is
tested directly against the real sample_listings.json fixture in
tests/test_pipeline.py -- that's the part worth being confident about.
This module's DB-touching functions (upsert_raw_listing,
fetch_tenant_canonical_properties, merge_into_canonical,
create_canonical_property) are written carefully but aren't exercised by
those tests, since they need a real Postgres connection this environment
doesn't have.

Simplification worth flagging: structural-field conflict resolution
(resolve_structural_field) only ever compares the canonical property's
*primary* listing source against the newly-merged record's source, not
every source ever linked to it. property_source_links tracks per-listing
merge scores, not per-field provenance, so "whichever source most
recently won this specific field" isn't tracked -- primary-source is the
simplification until/unless that's worth adding.
"""

from __future__ import annotations

import json

from conflict import pick_recency_winner, resolve_structural_field
from enrich import extract_amenities, extract_pet_policy
from matching import MERGE_THRESHOLD, find_best_match

REQUIRED_FIELDS = (
    "tenant_id",
    "source",
    "id",
    "address",
    "city",
    "state",
    "zip",
    "price",
    "bedrooms",
    "bathrooms",
    "sqft",
    "latitude",
    "longitude",
    "listedDate",
    "status",
    "description",
)

# README's structural/identity field list also includes coordinates, but
# those are floats -- two independently-reported lat/lon pairs for the
# same real-world property are practically never bit-for-bit equal, so
# the exact-equality "is there even a conflict" check resolve_structural_field
# relies on would misfire as a conflict on every single merge. Left out
# of conflict resolution here; the canonical property keeps whichever
# coordinates it was created with.
_STRUCTURAL_FIELD_KEYS = ("zip", "address", "bedrooms", "bathrooms", "sqft")


def process_event(conn, record: dict) -> None:
    """`record`: one MLS listing payload off mls.raw.ingested, shaped like
    a sample_listings.json entry plus a `tenant_id` the upstream poller
    stamped on (README > Event-Driven Ingestion Pipeline) -- `source`
    and `tenant_id` are independent, which is what lets e.g. A2/B8 land
    in the same tenant partition and still get merged.
    """
    missing = [field for field in REQUIRED_FIELDS if field not in record]
    if missing:
        raise ValueError(f"event missing required field(s): {', '.join(missing)}")

    upsert_raw_listing(conn, record)

    candidates = fetch_tenant_canonical_properties(conn, record["tenant_id"])
    best_candidate, score = find_best_match(candidates, _as_matchable(record))

    if best_candidate is not None and score >= MERGE_THRESHOLD:
        merge_into_canonical(conn, best_candidate, record, score)
    else:
        create_canonical_property(conn, record)


def _as_matchable(record: dict) -> dict:
    return {
        "address": record["address"],
        "latitude": record["latitude"],
        "longitude": record["longitude"],
        "bedrooms": record["bedrooms"],
        "bathrooms": record["bathrooms"],
        "sqft": record["sqft"],
    }


def upsert_raw_listing(conn, record: dict) -> None:
    conn.run(
        """
        INSERT INTO raw_listings (source, source_id, tenant_id, raw_payload, last_seen_at)
        VALUES (:source, :source_id, :tenant_id, :raw_payload, now())
        ON CONFLICT (source, source_id) DO UPDATE
            SET raw_payload = EXCLUDED.raw_payload, last_seen_at = now()
        """,
        source=record["source"],
        source_id=record["id"],
        tenant_id=record["tenant_id"],
        raw_payload=json.dumps(record),
    )


def fetch_tenant_canonical_properties(conn, tenant_id: str) -> list[dict]:
    rows = conn.run(
        """
        SELECT id, address, city, state, zip, latitude, longitude, bedrooms,
               bathrooms, sqft, price, status, description,
               primary_listing_source, primary_listing_source_id
        FROM canonical_properties
        WHERE tenant_id = :tenant_id
        """,
        tenant_id=tenant_id,
    )
    columns = [col["name"] for col in conn.columns]
    return [dict(zip(columns, row)) for row in rows]


def link_source(conn, canonical_id: int, record: dict, score: float, match_status: str) -> None:
    conn.run(
        """
        INSERT INTO property_source_links (canonical_property_id, source, source_id, merge_score, match_status)
        VALUES (:canonical_id, :source, :source_id, :merge_score, :match_status)
        ON CONFLICT (source, source_id) DO UPDATE
            SET canonical_property_id = EXCLUDED.canonical_property_id,
                merge_score = EXCLUDED.merge_score,
                match_status = EXCLUDED.match_status
        """,
        canonical_id=canonical_id,
        source=record["source"],
        source_id=record["id"],
        merge_score=score,
        match_status=match_status,
    )


def create_canonical_property(conn, record: dict) -> int:
    pet_policy = extract_pet_policy(record["description"])
    amenities = extract_amenities(record["description"])
    rows = conn.run(
        """
        INSERT INTO canonical_properties (
            tenant_id, address, city, state, zip, latitude, longitude,
            bedrooms, bathrooms, sqft, price, status, description,
            pet_policy, amenities, primary_listing_source,
            primary_listing_source_id, refreshed_from_listed_date
        ) VALUES (
            :tenant_id, :address, :city, :state, :zip, :latitude, :longitude,
            :bedrooms, :bathrooms, :sqft, :price, :status, :description,
            :pet_policy, :amenities, :source, :source_id, :listed_date
        ) RETURNING id
        """,
        tenant_id=record["tenant_id"],
        address=record["address"],
        city=record["city"],
        state=record["state"],
        zip=record["zip"],
        latitude=record["latitude"],
        longitude=record["longitude"],
        bedrooms=record["bedrooms"],
        bathrooms=record["bathrooms"],
        sqft=record["sqft"],
        price=record["price"],
        status=record["status"],
        description=record["description"],
        pet_policy=pet_policy,
        amenities=amenities,
        source=record["source"],
        source_id=record["id"],
        listed_date=record["listedDate"],
    )
    canonical_id = rows[0][0]
    link_source(conn, canonical_id, record, score=1.0, match_status="auto_merged")
    return canonical_id


def fetch_linked_raw_listings(conn, canonical_id: int) -> list[dict]:
    rows = conn.run(
        """
        SELECT rl.source, rl.raw_payload
        FROM property_source_links psl
        JOIN raw_listings rl ON rl.source = psl.source AND rl.source_id = psl.source_id
        WHERE psl.canonical_property_id = :canonical_id
        """,
        canonical_id=canonical_id,
    )
    linked = []
    for source, raw_payload in rows:
        payload = raw_payload if isinstance(raw_payload, dict) else json.loads(raw_payload)
        linked.append(
            {
                "source": source,
                "listedDate": payload["listedDate"],
                "price": payload["price"],
                "description": payload["description"],
                "status": payload["status"],
            }
        )
    return linked


def merge_into_canonical(conn, canonical: dict, record: dict, score: float) -> None:
    link_source(conn, canonical["id"], record, score=score, match_status="auto_merged")

    linked = fetch_linked_raw_listings(conn, canonical["id"])
    winner = pick_recency_winner(linked) if linked else record
    conn.run(
        """
        UPDATE canonical_properties
        SET price = :price, description = :description, status = :status
        WHERE id = :id
        """,
        id=canonical["id"],
        price=winner["price"],
        description=winner["description"],
        status=winner["status"],
    )

    for field_name in _STRUCTURAL_FIELD_KEYS:
        values_by_source = {
            canonical["primary_listing_source"]: canonical[field_name],
            record["source"]: record[field_name],
        }
        resolved_value, resolved = resolve_structural_field(field_name, values_by_source)
        if resolved and resolved_value != canonical[field_name]:
            conn.run(
                f"UPDATE canonical_properties SET {field_name} = :value WHERE id = :id",  # noqa: S608
                value=resolved_value,
                id=canonical["id"],
            )
