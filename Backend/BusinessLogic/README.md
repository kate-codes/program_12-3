# BusinessLogic

The prototype's API & Search Service (root README > API & Search Service): FastAPI backed by a real Postgres `listings` table — not the full multi-tenant `raw_listings`/`canonical_properties` schema, which is the ingestion pipeline's target once it exists, not this prototype's.

## Layout

```
app/
  main.py              FastAPI app, CORS, /health, exception -> 400 mapping
  database.py          engine/session (DATABASE_URL, or DB_HOST/DB_SECRET_ARN via Secrets Manager)
  models.py            SQLAlchemy Listing model
  validation.py        query-param parsing; raises ValidationError -> 400 (never a 422)
  scoring.py            relevance_score = 0.7 x price_proximity + 0.3 x recency_score
  text_attributes.py   petPolicy filter: classifies free-text `description` (no structured column)
  routers/properties.py GET /properties, GET /properties/{id}
seed.py                 idempotent loader: sample_listings.json -> listings table
Dockerfile
tests/                   pytest + FastAPI TestClient, against a throwaway sqlite file
```

## Running locally

```bash
python -m venv .venv && . .venv/Scripts/activate
pip install -r requirements-dev.txt

# Local Postgres or sqlite, not Secrets Manager:
export DATABASE_URL=sqlite:///./dev.db     # or a real postgresql+psycopg2://... URL

python seed.py                              # loads sample_listings.json
uvicorn app.main:app --reload               # http://localhost:8000/properties
```

## Testing

```bash
python -m pytest tests/
```

`tests/conftest.py` points `DATABASE_URL` at a throwaway sqlite file and seeds it from the real `sample_listings.json` before any test runs — so the tests exercise the README's own documented cases directly (`city=Nowhereville` -> empty 200, `minPrice=900000&maxPrice=100000` -> 400), not hand-rolled fixtures.

## Known gaps vs. a real deploy

- No Alembic — `main.py`'s lifespan handler just calls `Base.metadata.create_all()`. Fine for one table; revisit if/when this needs real migrations.
- CORS is wide open (`allow_origins=["*"]`). Deliberate: the deployed path is same-origin through CloudFront anyway (see `Infra/infra/frontend_stack.py`), and the API has no authN/Z per the root README's own scope.
