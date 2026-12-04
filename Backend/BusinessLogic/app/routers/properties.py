"""GET /properties and GET /properties/{id}.

Filtering (price/bedrooms/bathrooms/sqft/city/zip/status/keyword) runs as
real SQL `WHERE` clauses. `petPolicy` is classified from free-text
`description` in Python (no structured column for it in this schema --
see text_attributes.py), and relevance scoring is always app-level per
the README, so both happen after the SQL query returns candidate rows,
with pagination applied last over the fully filtered + scored + sorted
list. The dataset size this prototype targets (the sample fixtures,
not a real MLS feed) makes that a non-issue; a canonical_properties-scale
dataset would need petPolicy pushed into SQL too.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Listing
from ..scoring import relevance_score, resolve_target_budget
from ..schemas import ListingOut, PropertiesPage
from ..text_attributes import classify_pet_policy
from ..validation import parse_property_filters

router = APIRouter()


def _to_listing_out(listing: Listing, score: float) -> ListingOut:
    # Not `ListingOut.model_validate(listing)` -- `relevance_score` isn't a
    # column on `Listing`, it's computed here, so attribute-based
    # validation alone can't fill it in.
    return ListingOut(
        id=listing.id,
        source=listing.source,
        source_id=listing.source_id,
        address=listing.address,
        city=listing.city,
        state=listing.state,
        zip=listing.zip,
        price=listing.price,
        bedrooms=listing.bedrooms,
        bathrooms=listing.bathrooms,
        sqft=listing.sqft,
        latitude=listing.latitude,
        longitude=listing.longitude,
        listed_date=listing.listed_date,
        status=listing.status,
        description=listing.description,
        relevance_score=score,
    )


@router.get("/properties", response_model=PropertiesPage)
def list_properties(request: Request, db: Session = Depends(get_db)) -> PropertiesPage:
    filters = parse_property_filters(dict(request.query_params))

    query = db.query(Listing)
    if filters.min_price is not None:
        query = query.filter(Listing.price >= filters.min_price)
    if filters.max_price is not None:
        query = query.filter(Listing.price <= filters.max_price)
    if filters.min_bedrooms is not None:
        query = query.filter(Listing.bedrooms >= filters.min_bedrooms)
    if filters.max_bedrooms is not None:
        query = query.filter(Listing.bedrooms <= filters.max_bedrooms)
    if filters.min_bathrooms is not None:
        query = query.filter(Listing.bathrooms >= filters.min_bathrooms)
    if filters.max_bathrooms is not None:
        query = query.filter(Listing.bathrooms <= filters.max_bathrooms)
    if filters.min_sqft is not None:
        query = query.filter(Listing.sqft >= filters.min_sqft)
    if filters.city is not None:
        query = query.filter(func.lower(Listing.city) == filters.city.lower())
    if filters.zip is not None:
        query = query.filter(Listing.zip == filters.zip)
    if filters.status is not None:
        query = query.filter(Listing.status == filters.status)
    if filters.keyword is not None:
        query = query.filter(Listing.description.ilike(f"%{filters.keyword}%"))

    candidates = query.all()

    if filters.pet_policy is not None:
        candidates = [
            listing for listing in candidates if classify_pet_policy(listing.description) == filters.pet_policy
        ]

    target_budget = resolve_target_budget(filters.target_budget, filters.min_price, filters.max_price)
    today = date.today()
    scored = [
        (listing, relevance_score(
            price=listing.price,
            listed_date=date.fromisoformat(listing.listed_date),
            target_budget=target_budget,
            today=today,
        ))
        for listing in candidates
    ]
    scored.sort(key=lambda pair: pair[1], reverse=True)

    total = len(scored)
    start = (filters.page - 1) * filters.page_size
    page_slice = scored[start : start + filters.page_size]

    return PropertiesPage(
        results=[_to_listing_out(listing, score) for listing, score in page_slice],
        total=total,
        page=filters.page,
        page_size=filters.page_size,
    )


@router.get("/properties/{listing_id}", response_model=ListingOut)
def get_property(listing_id: int, db: Session = Depends(get_db)) -> ListingOut:
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail=f"No listing with id {listing_id}")

    today = date.today()
    score = relevance_score(
        price=listing.price,
        listed_date=date.fromisoformat(listing.listed_date),
        target_budget=None,
        today=today,
    )
    return _to_listing_out(listing, score)
