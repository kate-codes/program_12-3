"""Points DATABASE_URL at a throwaway sqlite file before any `app.*`
module gets imported, then loads the real sample_listings.json through
the real seed script -- the point of using the actual fixture data (not
hand-rolled test rows) is that the README's own documented edge cases
(A1/B7 near-duplicates, Nowhereville having no matches, the
900000/100000 min>max case) are exercised for free in the tests below.
"""

from __future__ import annotations

import os
import tempfile

import pytest

_fd, _path = tempfile.mkstemp(suffix=".db")
os.close(_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_path}"


@pytest.fixture(scope="session", autouse=True)
def seeded_database():
    from seed import seed

    seed()


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
