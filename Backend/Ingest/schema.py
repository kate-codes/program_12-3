"""DDL for the multi-tenant data layer (README > Data Modeling &
Deduplication Strategy): raw_listings, canonical_properties,
property_source_links, source_trust. `field_conflicts` is explicitly
future work per the README, not created here.

Plain SQL via pg8000, not an ORM -- a Lambda worker doing a handful of
upserts doesn't need one, and it keeps the deployment package small.
`ensure_schema` runs once per cold start (idempotent, `CREATE ... IF NOT
EXISTS`); this is a Lambda worker, not a migration tool, so there's no
Alembic here the way there might eventually be in BusinessLogic.
"""

from __future__ import annotations

from conflict import DEFAULT_SOURCE_TRUST

_DDL = """
CREATE TABLE IF NOT EXISTS raw_listings (
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    raw_payload JSONB NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (source, source_id)
);

CREATE TABLE IF NOT EXISTS canonical_properties (
    id SERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    zip TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    bedrooms INTEGER NOT NULL,
    bathrooms DOUBLE PRECISION NOT NULL,
    sqft INTEGER NOT NULL,
    price DOUBLE PRECISION NOT NULL,
    status TEXT NOT NULL,
    description TEXT NOT NULL,
    pet_policy TEXT,
    amenities TEXT[] NOT NULL DEFAULT '{}',
    -- README calls this `primary_listing_id`; split source/source_id
    -- here since raw_listings has no single-column id to point at.
    primary_listing_source TEXT NOT NULL,
    primary_listing_source_id TEXT NOT NULL,
    refreshed_from_listed_date DATE NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_canonical_properties_tenant_id ON canonical_properties (tenant_id);

CREATE TABLE IF NOT EXISTS property_source_links (
    id SERIAL PRIMARY KEY,
    canonical_property_id INTEGER NOT NULL REFERENCES canonical_properties (id),
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    merge_score DOUBLE PRECISION NOT NULL,
    match_status TEXT NOT NULL,
    UNIQUE (source, source_id)
);

CREATE TABLE IF NOT EXISTS source_trust (
    source TEXT NOT NULL,
    -- '' (not NULL) marks the source-level default row. Postgres treats
    -- every NULL as distinct from every other NULL for uniqueness/
    -- ON CONFLICT purposes, so a nullable field_name would silently
    -- break the upsert in seed_source_trust below -- re-seeding would
    -- insert a fresh duplicate default row on every cold start instead
    -- of updating the existing one.
    field_name TEXT NOT NULL DEFAULT '',
    trust_score DOUBLE PRECISION NOT NULL,
    UNIQUE (source, field_name)
);
"""


def ensure_schema(conn) -> None:
    for statement in _DDL.split(";"):
        statement = statement.strip()
        if statement:
            conn.run(statement)


def seed_source_trust(conn) -> None:
    for (source, field_name), score in DEFAULT_SOURCE_TRUST.items():
        conn.run(
            """
            INSERT INTO source_trust (source, field_name, trust_score)
            VALUES (:source, :field_name, :trust_score)
            ON CONFLICT (source, field_name) DO UPDATE SET trust_score = EXCLUDED.trust_score
            """,
            source=source,
            field_name=field_name or "",
            trust_score=score,
        )
