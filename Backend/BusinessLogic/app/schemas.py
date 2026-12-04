from __future__ import annotations

from pydantic import BaseModel


class ListingOut(BaseModel):
    id: int
    source: str
    source_id: str
    address: str
    city: str
    state: str
    zip: str
    price: float
    bedrooms: int
    bathrooms: float
    sqft: int
    latitude: float
    longitude: float
    listed_date: str
    status: str
    description: str
    relevance_score: float


class PropertiesPage(BaseModel):
    results: list[ListingOut]
    total: int
    page: int
    page_size: int
