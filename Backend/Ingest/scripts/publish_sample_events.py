"""Dev/manual-test helper: publishes sample_listings.json onto the real
`mls-raw-ingested` SQS queue, so the deployed Lambda can be exercised
without a real MLS feed. Not part of the Lambda deployment package --
excluded via the `exclude=` list on `lambda_.Code.from_asset(...)` in
Infra/infra/ingestion_stack.py.

    python scripts/publish_sample_events.py <queue-url> [tenant_id]
"""

from __future__ import annotations

import json
import os
import sys

import boto3

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SAMPLE_LISTINGS_PATH = os.path.join(_REPO_ROOT, "sample_listings.json")


def main() -> None:
    if len(sys.argv) < 2:
        print(f"usage: {sys.argv[0]} <queue-url> [tenant_id]", file=sys.stderr)
        raise SystemExit(1)

    queue_url = sys.argv[1]
    tenant_id = sys.argv[2] if len(sys.argv) > 2 else "demo-tenant"

    with open(SAMPLE_LISTINGS_PATH) as f:
        records = json.load(f)

    sqs = boto3.client("sqs")
    for record in records:
        event = {"tenant_id": tenant_id, **record}
        sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(event))

    print(f"Published {len(records)} events to {queue_url} (tenant_id={tenant_id})")


if __name__ == "__main__":
    main()
