from enrich import extract_amenities, extract_pet_policy


def test_pet_friendly_is_allowed():
    assert extract_pet_policy("Bright condo. Pet friendly.") == "allowed"


def test_pets_allowed_is_allowed():
    assert extract_pet_policy("Pets allowed, great location.") == "allowed"


def test_no_pets_is_not_allowed():
    assert extract_pet_policy("Quiet building, no pets.") == "not_allowed"


def test_no_pets_due_to_hoa_is_not_allowed():
    # Must not fall through to "restricted" just because "restrictions"
    # also appears in the same sentence -- negation wins.
    assert extract_pet_policy("Lovely unit, no pets due to HOA restrictions.") == "not_allowed"


def test_pet_restrictions_apply_is_restricted():
    assert extract_pet_policy("Spacious yard. Pet restrictions apply.") == "restricted"


def test_no_mention_is_unknown():
    assert extract_pet_policy("Great view of the park.") is None


def test_amenities_extraction():
    description = "Garage parking, community pool, and a quiet cul-de-sac near Metro."
    assert extract_amenities(description) == ["cul_de_sac", "garage", "pool", "transit"]


def test_no_amenities_found():
    assert extract_amenities("Nothing special here.") == []
