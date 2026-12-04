# Ingest

The event-driven ingestion pipeline's Lambda worker (root README > Event-Driven Ingestion Pipeline): validates, normalizes, dedupes, and enriches MLS feed events off the `mls-raw-ingested` SQS queue, writing into the multi-tenant `raw_listings`/`canonical_properties`/`property_source_links`/`source_trust` schema.

## Layout

```
handler.py       Lambda entrypoint, SQS batch + partial-batch-failure handling
pipeline.py        orchestration: upsert raw_listings, match, merge-or-create, refresh/resolve
matching.py          merge_score: address similarity + Haversine distance + structural parity
conflict.py           recency-based field refresh; source_trust-based conflict resolution
normalize.py            address normalization (St -> Street, Apt -> Unit, ...)
enrich.py                 pet_policy / amenities extraction from free-text description
schema.py                  DDL + idempotent ensure_schema() + static source_trust seeding
db.py                        pg8000 connection (local env vars, or DB_SECRET_ARN via Secrets Manager)
scripts/publish_sample_events.py   dev helper: pushes sample_listings.json onto a real SQS queue
tests/                                normalize/matching/enrich/conflict unit tests, plus
                                      test_pipeline.py clustering the real sample_listings.json
```

## Message shape

One SQS message body = one MLS listing payload shaped like a `sample_listings.json` entry, plus a `tenant_id` the (not-yet-built) upstream poller stamps on at ingestion time — see `pipeline.py`'s docstring. `source` and `tenant_id` are independent; that's what lets e.g. `A2`/`B8` land in the same tenant partition and still merge.

## Testing

```bash
python -m venv .venv && . .venv/Scripts/activate
pip install -r requirements-dev.txt
python -m pytest tests/
```

No database needed for the test suite — `matching.py`/`conflict.py`/`normalize.py`/`enrich.py` are pure functions, and `tests/test_pipeline.py` specifically clusters the real `sample_listings.json` fixture (no mocks) to check that the root README's own documented duplicate pairs (`A1`/`B7`, `A2`/`B8`, `A3`/`B9`, `A5`/`B11`) actually end up merged under `matching.py`'s weights/threshold, and the other 4 records don't.

## Known gaps vs. a real deploy

- `handler.py`/`db.py`/`pipeline.py`'s actual DB calls aren't exercised by any test here — they need a real Postgres connection, which this environment doesn't have. Written carefully, reviewed, but not run end-to-end; worth a real integration test against a Postgres container before trusting it in production.
- `MERGE_THRESHOLD` and the address/distance/structural weights in `matching.py` are a judgment call tuned to pass against the sample fixture, not learned from real merge/reject history — same "static now, learn later" posture as `source_trust` (README > Future Work > Learned Trust Scoring).
- Structural-field conflict resolution only compares the canonical property's primary listing source against the newly-merged record's source, not full per-field provenance across every linked source — see the comment in `pipeline.py`.
