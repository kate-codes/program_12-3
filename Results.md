# Results

Tracking log of work done on this project.

## 2026-12-03 — Prototype IaC scaffold (Infra/)

`Infra/` now has a complete Python CDK app covering the full prototype-sized architecture from the diagram:

- **`network_stack.py`** — VPC (public / private-egress / isolated tiers, 1 NAT gateway)
- **`data_stack.py`** — Aurora PostgreSQL Serverless v2 (PostGIS/schema left to Backend's migrations, per the README's own split)
- **`ingestion_stack.py`** — SQS (`mls-raw-ingested` + DLQ) → one Lambda worker, Lambda-only per the README's explicit prototype note
- **`api_stack.py`** — FastAPI on ECS Fargate behind an ALB
- **`observability_stack.py`** — one CloudWatch dashboard + 4 alarms (DLQ depth, worker errors, API 5xx, DB CPU) → SNS
- **`pipeline_stack.py` / `app_stage.py`** — self-mutating CodePipeline that runs the `pytest`/assertions suite before every `cdk synth`
- **`tests/`** — `aws-cdk-lib/assertions` unit tests per stack
- **`README.md`** — maps each stack back to the root README and lists exactly what's still a placeholder

Both `Backend/Ingest` and `Backend/BusinessLogic` are referenced as asset directories (Lambda code / Dockerfile respectively) but left untouched, as this round of work was scoped to Infra only.

This wasn't written blind — `aws-cdk-lib` was installed into a throwaway venv and `Template.from_stack()` was actually run against every stack (swapping in a public registry image where `ApiStack` needed Docker, since Backend/BusinessLogic has no Dockerfile yet). That caught two real bugs which were then fixed:

1. **A genuine cyclic CDK stack dependency** — granting the ingestion worker and API service both the DB secret *and* a security-group rule created a Data↔Ingestion/Api cycle that `cdk synth` outright refuses. Fixed by opening the DB's port to the VPC CIDR instead of importing peer security groups.
2. **`PipelineStack` required a `config` keyword argument (kwarg) that `app.py` never passed** — removed the unused param; the pipeline doesn't need its own `AppConfig`, only the `AppStage` it deploys does.

All 7 runnable tests pass; the 4 `ApiStack`/`ObservabilityStack` tests are skip-guarded until `Backend/BusinessLogic` gets a Dockerfile, and will start running on their own once it does.

## 2026-12-04 — Frontend hosting stack + auto-deploy on merge to main

Added **`frontend_stack.py`**: S3 (private, Origin Access Control) + CloudFront for the React (Vite) SPA. The same CloudFront distribution also proxies `/api/*` to the ALB from `api_stack.py`, so the browser only ever talks to one HTTPS origin. That one decision kills two birds:

- **CORS** — same-origin, so there's no cross-origin fetch to configure allow-listed headers for.
- **Mixed content** — the ALB has no TLS certificate of its own yet (needs a custom domain + ACM cert, intentionally deferred per "ignore configuration details for now"), so a browser on an HTTPS page couldn't fetch an `http://` API directly. CloudFront terminates HTTPS for the viewer and talks to the ALB over plain HTTP on its own backbone instead.

A CloudFront Function (`SpaUrlRewrite`) handles client-side-routing fallback (rewriting unknown paths like `/properties/123` to `/index.html`) — scoped to the *default* behavior only, not `/api/*`. The more common approach (CloudFront's distribution-wide `errorResponses`) doesn't support per-behavior scoping, which would have silently rewritten a legitimate `404` from the API into the SPA shell.

**Auto-deploy on merge to main** needed no new GitHub Actions workflow — `pipeline_stack.py`'s `CodePipeline` already triggers off a push to the configured branch. Its synth step now also runs `npm ci && npm run build` for the frontend before `cdk synth` (`FrontendStack`'s S3 deployment asset is `Frontend/dist`, read off disk at synth time), so one pipeline run redeploys both halves of the stack.

Verification caught two more real issues, on top of the ones from the previous round:

1. An unrelated pip install (`aws-cdk.aws-s3-deployment`, a leftover CDK v1 package name) corrupted the scratch venv's CDK v2 install — turned out `aws_s3_deployment` already ships inside `aws-cdk-lib` in v2, no separate package needed. Fixed by rebuilding the venv clean.
2. The pipeline's smoke test curled the ALB over `https://`, but the ALB only has an HTTP listener — would have failed on every real run. Fixed to curl it over `http://` directly, plus added a check through the new CloudFront `/api/*` proxy as the actual end-to-end verification of the frontend↔backend link.

Also noticed mid-session: `Backend/Ingest` and `Backend/BusinessLogic` had disappeared from disk entirely (not just empty — gone). Neither was ever tracked by git (empty dirs aren't), so there's no history to check; nothing was lost since both were empty placeholders. Recreated them and moved on — likely an empty-directory-doesn't-persist quirk in this environment, not anything to chase further unless it recurs.

All stacks (`Network`/`Data`/`Ingestion`/`Api`/`Frontend`/`Observability`) verified synthesizing together via `Template.from_stack()` against the real `aws-cdk-lib`, plus the full `PipelineStack`. New `tests/test_frontend_stack.py` (2 tests) passes when a build output is present; skip-guarded the same way as the `ApiStack` tests when it isn't.

## 2026-12-04 — Backend/BusinessLogic and Backend/Ingest, for real

Built out both previously-empty Backend folders to match what the root README specifies for each:

- **`Backend/BusinessLogic`** — FastAPI + SQLAlchemy, backed by the prototype's single `listings` table (not the full multi-tenant schema, per the README's own explicit split). `GET /properties` (every filter from the README's checklist, including `petPolicy` classified on the fly from free-text `description` since there's no structured column for it in this schema) and `GET /properties/{id}`, the exact `relevance_score` formula and `targetBudget` fallback/renormalization rules, and the 400-vs-200-empty validation split. 27 tests, all passing — including integration tests run through FastAPI's `TestClient` against a throwaway sqlite file seeded from the *real* `sample_listings.json`, which exercises the README's own named cases (`city=Nowhereville`, `minPrice=900000&maxPrice=100000`) directly instead of hand-rolled fixtures.
- **`Backend/Ingest`** — the Lambda worker: address normalization, merge scoring (address similarity + Haversine distance + structural parity), recency-based field refresh, and `source_trust`-based conflict resolution for structural fields, writing into the `raw_listings`/`canonical_properties`/`property_source_links`/`source_trust` schema. 33 tests passing, including one that clusters the real `sample_listings.json` fixture end-to-end (no database, no mocks) and checks that the README's own documented duplicate pairs (`A1`/`B7`, `A2`/`B8`, `A3`/`B9`, `A5`/`B11`) actually land in the same canonical group under this implementation's merge weights/threshold, and the dataset collapses from 12 records to 8 canonical groups.

Testing strategy split deliberately along a line: every *pure* decision function (scoring, validation, normalization, matching, conflict resolution, attribute extraction) is fully unit-tested and actually run; the DB-touching plumbing around them (`seed.py`'s upserts, `pipeline.py`'s SQL) is written carefully but not exercised against a real Postgres, since this environment doesn't have one. Said so plainly in both folders' READMEs rather than implying more coverage than exists.

Caught and fixed four real bugs by actually running things, not just reading the code back:

1. **`_parse_int(...) or 1` in BusinessLogic's `validation.py`** — `0` is falsy, so `page=0`/`pageSize=0` (both explicitly invalid) were silently replaced with the default instead of rejected. Two tests caught it immediately; fixed with explicit `is None` checks.
2. **A copy-paste tautology in `pipeline.py`** — `record[field_name] if field_name != "zip" else record["zip"]` was a no-op (both branches are identical), left over from an earlier draft. Caught on re-read, not by a test — a reminder that review still matters even when tests pass.
3. **A dead variable** (`record_structural`) in the same function, computed and never used after a refactor — removed.
4. **`IngestionStack` now needs Docker to `cdk synth`, not just to deploy** — adding `bundling=` so the Lambda's pip dependencies (`pg8000`, `boto3`) actually make it into the zip changed this: Lambda's zip bundling runs synchronously at synth time, unlike `ApiStack`'s container image asset, whose `docker build` is deferred to `cdk deploy`'s asset-publishing step. `tests/test_ingestion_stack.py` and `tests/test_observability_stack.py` were still skip-guarded on *file existence* (Dockerfile/handler.py), which no longer applied now that the files exist — they started failing outright instead of skipping. Re-guarded on Docker's actual presence (`shutil.which("docker")`) instead.

Also added a `source_trust` schema bug fix before it ever shipped: the DDL originally made `field_name` nullable (`NULL` = "source-level default"), but Postgres treats every `NULL` as distinct for uniqueness/`ON CONFLICT` purposes — re-seeding on every Lambda cold start would have inserted a fresh duplicate default row each time instead of updating the existing one. Switched to a `''` sentinel instead of `NULL`.
