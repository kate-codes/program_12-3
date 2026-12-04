"""Idempotently loads sample_listings.json into the `listings` table.

    python seed.py

Upserts by (source, source_id) -- re-running this is always safe, it
never duplicates rows. The JSON's `id` field maps to `source_id` here;
the table's own `id` is a synthetic PK (see app/models.py for why).
"""

from __future__ import annotations

import json
import os

from app.database import Base, get_engine
from app.models import Listing
from sqlalchemy.orm import Session

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SAMPLE_LISTINGS_PATH = os.path.join(_REPO_ROOT, "sample_listings.json")


def seed(sample_path: str = SAMPLE_LISTINGS_PATH) -> int:
    engine = get_engine()
    Base.metadata.create_all(engine)

    with open(sample_path) as f:
        records = json.load(f)

    upserted = 0
    with Session(engine) as session:
        for record in records:
            existing = (
                session.query(Listing)
                .filter(Listing.source == record["source"], Listing.source_id == record["id"])
                .one_or_none()
            )
            row = existing or Listing(source=record["source"], source_id=record["id"])
            row.address = record["address"]
            row.city = record["city"]
            row.state = record["state"]
            row.zip = record["zip"]
            row.price = record["price"]
            row.bedrooms = record["bedrooms"]
            row.bathrooms = record["bathrooms"]
            row.sqft = record["sqft"]
            row.latitude = record["latitude"]
            row.longitude = record["longitude"]
            row.listed_date = record["listedDate"]
            row.status = record["status"]
            row.description = record["description"]
            if existing is None:
                session.add(row)
            upserted += 1
        session.commit()
    return upserted


if __name__ == "__main__":
    count = seed()
    print(f"Seeded/updated {count} listings")
