"""pg8000 connection, resolved the same two ways as BusinessLogic's
app/database.py: explicit env vars for local dev, or DB_HOST/DB_PORT/
DB_NAME + DB_SECRET_ARN (Secrets Manager) for the deployed Lambda. Two
independent modules, not a shared import -- BusinessLogic (Docker/ECS)
and Ingest (Lambda zip) are packaged completely separately, so there's
no monorepo-shared library to put this in without adding a third
packaging unit for a few dozen lines.
"""

from __future__ import annotations

import json
import os

import pg8000.native


def get_connection() -> pg8000.native.Connection:
    user = os.environ.get("PGUSER")
    password = os.environ.get("PGPASSWORD")
    host = os.environ.get("PGHOST")
    port = int(os.environ.get("PGPORT", "5432"))
    database = os.environ.get("PGDATABASE", "listings")

    if user and password and host:
        return pg8000.native.Connection(user=user, password=password, host=host, port=port, database=database)

    import boto3

    secret_arn = os.environ["DB_SECRET_ARN"]
    host = os.environ["DB_HOST"]
    port = int(os.environ.get("DB_PORT", "5432"))
    database = os.environ.get("DB_NAME", "listings")

    client = boto3.client("secretsmanager")
    secret = json.loads(client.get_secret_value(SecretId=secret_arn)["SecretString"])
    return pg8000.native.Connection(
        user=secret["username"], password=secret["password"], host=host, port=port, database=database
    )
