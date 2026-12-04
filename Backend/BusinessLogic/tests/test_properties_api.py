"""Integration tests against the real sample_listings.json fixture
(loaded by the `seeded_database` conftest fixture), exercising the exact
two scenarios the root README calls out by name: `city=Nowhereville`
(valid params, zero matches -> 200) and `minPrice=900000&maxPrice=100000`
(malformed params -> 400).
"""


def test_unfiltered_list_returns_all_twelve_sample_listings(client):
    response = client.get("/properties", params={"pageSize": 100})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 12
    assert len(body["results"]) == 12


def test_nowhereville_is_a_valid_empty_result_not_an_error(client):
    response = client.get("/properties", params={"city": "Nowhereville"})
    assert response.status_code == 200
    body = response.json()
    assert body["results"] == []
    assert body["total"] == 0


def test_min_price_over_max_price_is_a_400_with_structured_error(client):
    response = client.get("/properties", params={"minPrice": 900_000, "maxPrice": 100_000})
    assert response.status_code == 400
    assert "error" in response.json()


def test_page_size_zero_is_a_400_with_structured_error(client):
    response = client.get("/properties", params={"pageSize": 0})
    assert response.status_code == 400
    assert "pageSize" in response.json()["error"]


def test_negative_page_size_is_a_400_with_structured_error(client):
    response = client.get("/properties", params={"pageSize": -5})
    assert response.status_code == 400
    assert "pageSize" in response.json()["error"]


def test_pagination_slices_the_full_result_set(client):
    first_page = client.get("/properties", params={"pageSize": 5, "page": 1}).json()
    second_page = client.get("/properties", params={"pageSize": 5, "page": 2}).json()
    assert len(first_page["results"]) == 5
    assert len(second_page["results"]) == 5
    assert first_page["total"] == second_page["total"] == 12
    first_ids = {row["id"] for row in first_page["results"]}
    second_ids = {row["id"] for row in second_page["results"]}
    assert first_ids.isdisjoint(second_ids)


def test_every_listing_carries_a_relevance_score(client):
    body = client.get("/properties", params={"pageSize": 100}).json()
    for row in body["results"]:
        assert 0.0 <= row["relevance_score"] <= 1.0


def test_get_single_property_by_id(client):
    listing_id = client.get("/properties", params={"pageSize": 1}).json()["results"][0]["id"]
    response = client.get(f"/properties/{listing_id}")
    assert response.status_code == 200
    assert response.json()["id"] == listing_id


def test_get_missing_property_is_404(client):
    response = client.get("/properties/999999")
    assert response.status_code == 404


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
