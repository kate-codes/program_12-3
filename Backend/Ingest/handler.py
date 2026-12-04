"""Lambda entrypoint. Consumes batches off the `mls-raw-ingested` SQS
queue (see Infra/infra/ingestion_stack.py), one message per MLS listing
event -- see pipeline.py's docstring for the assumed message shape.

Uses SQS's partial-batch-failure response (`batchItemFailures`, enabled
on the event source mapping via `report_batch_item_failures=True`): one
malformed record in a batch returns the rest, not the whole batch, back
to the queue for redelivery -- the other records in that batch were
processed successfully and shouldn't be retried too.
"""

from __future__ import annotations

import json

from db import get_connection
from pipeline import process_event
from schema import ensure_schema, seed_source_trust


def handler(event: dict, context) -> dict:
    conn = get_connection()
    try:
        ensure_schema(conn)
        seed_source_trust(conn)

        batch_item_failures = []
        for record in event.get("Records", []):
            try:
                process_event(conn, json.loads(record["body"]))
            except Exception:
                batch_item_failures.append({"itemIdentifier": record["messageId"]})

        return {"batchItemFailures": batch_item_failures}
    finally:
        conn.close()
