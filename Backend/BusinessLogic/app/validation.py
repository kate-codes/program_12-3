"""Query-param parsing and validation for GET /properties.

Params arrive as plain strings (not typed FastAPI query params) on
purpose: FastAPI's own type coercion on a typed query param (`minPrice:
float`) fails with a 422 and FastAPI's own error schema, not the 400 +
`{"error": "..."}` body the root README's Input Validation section
specifies. Parsing by hand keeps every rejection on one path, with one
body shape, regardless of whether the problem is "not a number" or
"minPrice > maxPrice".

Two distinct failure shapes, per the README:
- Malformed/self-contradictory params (this module's job): raise
  `ValidationError` -> the router turns that into a 400, query never runs.
- Well-formed params, zero matches: NOT this module's job -- that's a
  normal 200 with an empty `results` array, decided after the query runs.
"""

from __future__ import annotations

from dataclasses import dataclass


class ValidationError(ValueError):
    pass


def _parse_float(raw: dict[str, str], key: str) -> float | None:
    value = raw.get(key)
    if value is None or value == "":
        return None
    try:
        return float(value)
    except ValueError:
        raise ValidationError(f"{key} ({value}) must be a number") from None


def _parse_int(raw: dict[str, str], key: str) -> int | None:
    value = raw.get(key)
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        raise ValidationError(f"{key} ({value}) must be a whole number") from None


def _check_non_negative(value: float | int | None, key: str) -> None:
    if value is not None and value < 0:
        raise ValidationError(f"{key} ({value}) cannot be negative")


def _check_range(min_value, max_value, min_key: str, max_key: str) -> None:
    if min_value is not None and max_value is not None and min_value > max_value:
        raise ValidationError(f"{min_key} ({min_value}) cannot exceed {max_key} ({max_value})")


@dataclass(frozen=True)
class PropertyFilters:
    min_price: float | None
    max_price: float | None
    min_bedrooms: int | None
    max_bedrooms: int | None
    min_bathrooms: float | None
    max_bathrooms: float | None
    min_sqft: int | None
    city: str | None
    zip: str | None
    status: str | None
    pet_policy: str | None
    keyword: str | None
    target_budget: float | None
    page: int
    page_size: int


_VALID_STATUSES = {"active", "pending", "sold"}
_VALID_PET_POLICIES = {"allowed", "not_allowed", "restricted"}


def parse_property_filters(raw: dict[str, str]) -> PropertyFilters:
    min_price = _parse_float(raw, "minPrice")
    max_price = _parse_float(raw, "maxPrice")
    min_bedrooms = _parse_int(raw, "minBedrooms")
    max_bedrooms = _parse_int(raw, "maxBedrooms")
    min_bathrooms = _parse_float(raw, "minBathrooms")
    max_bathrooms = _parse_float(raw, "maxBathrooms")
    min_sqft = _parse_int(raw, "sqft")
    target_budget = _parse_float(raw, "targetBudget")
    # Not `_parse_int(...) or 1` -- 0 is falsy, so that idiom would treat
    # an explicit, invalid `page=0`/`pageSize=0` as "not given" and
    # silently default it away instead of rejecting it below.
    parsed_page = _parse_int(raw, "page")
    page = 1 if parsed_page is None else parsed_page
    parsed_page_size = _parse_int(raw, "pageSize")
    page_size = 20 if parsed_page_size is None else parsed_page_size

    for value, key in (
        (min_price, "minPrice"),
        (max_price, "maxPrice"),
        (min_bedrooms, "minBedrooms"),
        (max_bedrooms, "maxBedrooms"),
        (min_bathrooms, "minBathrooms"),
        (max_bathrooms, "maxBathrooms"),
        (min_sqft, "sqft"),
        (target_budget, "targetBudget"),
    ):
        _check_non_negative(value, key)

    _check_range(min_price, max_price, "minPrice", "maxPrice")
    _check_range(min_bedrooms, max_bedrooms, "minBedrooms", "maxBedrooms")
    _check_range(min_bathrooms, max_bathrooms, "minBathrooms", "maxBathrooms")

    if page < 1:
        raise ValidationError(f"page ({page}) must be 1 or greater")
    if page_size <= 0:
        raise ValidationError(f"pageSize ({page_size}) must be greater than 0")

    status = raw.get("status") or None
    if status is not None and status not in _VALID_STATUSES:
        raise ValidationError(f"status ({status}) must be one of {sorted(_VALID_STATUSES)}")

    pet_policy = raw.get("petPolicy") or None
    if pet_policy is not None and pet_policy not in _VALID_PET_POLICIES:
        raise ValidationError(f"petPolicy ({pet_policy}) must be one of {sorted(_VALID_PET_POLICIES)}")

    return PropertyFilters(
        min_price=min_price,
        max_price=max_price,
        min_bedrooms=min_bedrooms,
        max_bedrooms=max_bedrooms,
        min_bathrooms=min_bathrooms,
        max_bathrooms=max_bathrooms,
        min_sqft=min_sqft,
        city=raw.get("city") or None,
        zip=raw.get("zip") or None,
        status=status,
        pet_policy=pet_policy,
        keyword=raw.get("keyword") or None,
        target_budget=target_budget,
        page=page,
        page_size=page_size,
    )
