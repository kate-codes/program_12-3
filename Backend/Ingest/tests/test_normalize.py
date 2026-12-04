from normalize import normalize_address


def test_street_suffix_expansion():
    assert normalize_address("123 Main St, Apt 4B") == "123 Main Street, Unit 4B"


def test_already_normalized_address_is_unchanged():
    assert normalize_address("123 Main Street, Unit 4B") == "123 Main Street, Unit 4B"


def test_road_and_court_suffixes():
    assert normalize_address("789 Pine Rd") == "789 Pine Road"
    assert normalize_address("55 Elm Ct") == "55 Elm Court"


def test_does_not_mangle_unrelated_words():
    # "Stone" contains no whole-word match for "st" -- must not become "Streetone".
    assert normalize_address("12 Stone Ave") == "12 Stone Avenue"
