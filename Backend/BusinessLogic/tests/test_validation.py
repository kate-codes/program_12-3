import pytest

from app.validation import ValidationError, parse_property_filters


def test_defaults_when_nothing_is_given():
    filters = parse_property_filters({})
    assert filters.page == 1
    assert filters.page_size == 20
    assert filters.min_price is None


def test_min_price_over_max_price_is_rejected():
    with pytest.raises(ValidationError, match=r"minPrice \(900000(\.0)?\) cannot exceed maxPrice \(100000(\.0)?\)"):
        parse_property_filters({"minPrice": "900000", "maxPrice": "100000"})


def test_non_numeric_price_is_rejected():
    with pytest.raises(ValidationError, match="minPrice"):
        parse_property_filters({"minPrice": "abc"})


def test_negative_bedrooms_is_rejected():
    with pytest.raises(ValidationError, match="minBedrooms"):
        parse_property_filters({"minBedrooms": "-1"})


def test_page_size_must_be_positive():
    with pytest.raises(ValidationError, match="pageSize"):
        parse_property_filters({"pageSize": "0"})


def test_negative_page_size_is_rejected():
    with pytest.raises(ValidationError, match="pageSize"):
        parse_property_filters({"pageSize": "-5"})


def test_page_must_be_at_least_one():
    with pytest.raises(ValidationError, match="page"):
        parse_property_filters({"page": "0"})


def test_unknown_status_is_rejected():
    with pytest.raises(ValidationError, match="status"):
        parse_property_filters({"status": "demolished"})


def test_well_formed_filters_with_no_matches_do_not_raise():
    # city=Nowhereville -- the README's own no-results example. Parsing
    # succeeds; it's the query that comes back empty, not the params
    # that are invalid.
    filters = parse_property_filters({"city": "Nowhereville"})
    assert filters.city == "Nowhereville"
