# Infra

AWS CDK (Python) for the architecture in the [root README](../README.md#diagram) — prototype-sized, not the full production shape. One CDK app, six stacks per environment, grouped into a `Stage` and deployed by a self-mutating pipeline.

## Layout

```
Infra/
  app.py                     entrypoint: deploys PipelineStack
  cdk.json                   CDK app config + context (repo/connection placeholders)
  requirements.txt           aws-cdk-lib, constructs
  infra/
    config.py                AppConfig (naming/prefix) + deploy_env()
    network_stack.py         VPC: public / private-egress / isolated, 1 NAT gateway
    data_stack.py            Aurora PostgreSQL Serverless v2 (writer-only)
    ingestion_stack.py       SQS (mls-raw-ingested + DLQ) -> one Lambda worker
    api_stack.py              FastAPI on ECS Fargate behind an ALB
    frontend_stack.py         React (Vite) SPA: S3 + CloudFront, proxies /api/* to the ALB
    observability_stack.py   CloudWatch dashboard + alarms -> SNS
    app_stage.py              wires the six stacks together as one environment
    pipeline_stack.py         self-mutating CodePipeline (CDK Pipelines)
  tests/                      aws-cdk-lib/assertions unit tests (the README's
                               "automated testing hooks" requirement), run by
                               the pipeline's synth step before any deploy
```

## How this maps to the root README

| README concept | Where |
|---|---|
| "a self-mutating CI/CD pipeline (pipelines.CodePipeline)" | `pipeline_stack.py` |
| "automated testing hooks (ShellStep and aws-cdk-lib/assertions)" | `pipeline_stack.py` runs `pytest tests/` in the synth `ShellStep`; the tests themselves use `aws_cdk.assertions` |
| "observability constructs (aws-cloudwatch)" | `observability_stack.py` |
| Event-driven ingestion (Kafka/SQS + Lambda/ECS) | `ingestion_stack.py` — SQS chosen over Kafka/MSK for a single-queue prototype (see root README > Tradeoffs); Lambda-only per the root README's explicit prototype note, not ECS yet |
| Multi-Tenant Data Layer (Aurora PostgreSQL + PostGIS) | `data_stack.py` provisions the cluster; PostGIS extension + schema (`raw_listings`, `canonical_properties`, etc.) is created by the Backend seed/migration script against this stack's `DbEndpoint`/`DbSecretArn` outputs, not by CDK |
| API & Search Service (FastAPI) | `api_stack.py` — ECS Fargate + ALB, not Lambda, since it's sustained request traffic rather than bursty (same cost logic the root README applies to ingestion workers, pointed the other way) |
| React + TypeScript SPA | `frontend_stack.py` — S3 (private, OAC) + CloudFront. The same distribution proxies `/api/*` to the ALB, so the browser only ever talks to one HTTPS origin: no CORS config and no mixed-content problem from an ALB that has no TLS certificate of its own yet |

## How "auto-deploy on merge to main" works

There's no separate GitHub Actions workflow. `pipeline_stack.py`'s `CodePipeline` already triggers off a push to the configured branch (via the CodeStar connection — see placeholders below); its synth step now also runs `npm run build` for the frontend before `cdk synth`, so the same pipeline run that redeploys the backend stacks rebuilds and republishes the SPA. One trigger, one pipeline, both halves of the stack.

## What this doesn't include yet

- **Backend code exists now, but `IngestionStack` needs Docker to synth.** `Backend/BusinessLogic` (FastAPI + SQLAlchemy, a `Dockerfile`) and `Backend/Ingest` (the Lambda worker: `handler.py`, `pipeline.py`, `matching.py`, `conflict.py`, `normalize.py`, `enrich.py`, `schema.py`, `db.py`) both have real code — see their own READMEs. Two different asset-bundling mechanisms, two different Docker requirements:
  - `ApiStack` builds `Backend/BusinessLogic`'s Dockerfile via `ecs.ContainerImage.from_asset()` — the actual `docker build` is deferred to `cdk deploy`'s asset-publishing step, so `cdk synth`/`Template.from_stack()` on `ApiStack` works fine even without Docker installed (verified in this sandbox, which has no Docker).
  - `IngestionStack` bundles `Backend/Ingest/requirements.txt` (`pg8000`, `boto3`) into the Lambda zip via a Docker-based build step (`lambda_.Code.from_asset(..., bundling=...)`) — that bundling runs synchronously at `cdk synth` time, so `IngestionStack` (and anything downstream of it, like `ObservabilityStack`) genuinely cannot synth without Docker. `tests/test_ingestion_stack.py` and `tests/test_observability_stack.py` skip when `docker` isn't on `PATH`; `tests/test_api_stack.py` has no such guard and does run here.
- **Frontend code.** `frontend_stack.py` deploys `Frontend/dist` to S3 — that's `npm run build`'s output, not something checked into the repo, and `Frontend` has no `package.json`/Vite scaffold yet either. `pipeline_stack.py`'s synth step runs `cd Frontend && npm ci && npm run build` before `cdk synth`, so it'll fail the same way until a Vite app exists there. `tests/test_frontend_stack.py` is skipped until `Frontend/dist` exists, same pattern as the backend placeholders above.
- **Real account/region and Git remote.** `cdk.json`'s `program-12-3:github_repo` and `program-12-3:codestar_connection_arn` are placeholders — fill them in once this repo has a GitHub remote and a CodeStar connection has been created in the target AWS account; `pipeline_stack.py` can't guess either.
- **A custom domain + ACM certificate.** Both the CloudFront distribution and the ALB currently use their AWS-assigned domain names (`*.cloudfront.net` / `*.elb.amazonaws.com`). The browser-facing side is fine as-is (CloudFront always terminates HTTPS on its own domain, cert or not); the ALB stays HTTP-only, which is why `frontend_stack.py` proxies to it through CloudFront rather than having the browser hit it directly. Add a Route53 zone + ACM cert + `domain_names=`/`certificate=` on the `Distribution` once there's a real domain to put here.
- **Multi-tenant schema/RLS, canonical-property merge logic, HITL conflict review** — all application/schema concerns per the root README, not infra.

## Local commands (once Backend exists and credentials/context are filled in)

```bash
cd Infra
python -m venv .venv && . .venv/Scripts/activate   # or source .venv/bin/activate
pip install -r requirements-dev.txt
pytest tests/
cdk synth
cdk deploy Program123-Pipeline   # one-time bootstrap; the pipeline deploys itself after that
```
