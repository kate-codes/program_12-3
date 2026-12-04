"""DB engine/session setup.

Connection resolution order:
1. `DATABASE_URL` env var, verbatim -- local dev and tests (e.g. a plain
   sqlite file or a local Postgres), no AWS calls involved.
2. `DB_HOST`/`DB_PORT`/`DB_NAME` + `DB_SECRET_ARN` env vars -- the deployed
   shape. `DB_SECRET_ARN` points at the Aurora-generated Secrets Manager
   secret DataStack creates (see Infra/infra/data_stack.py); credentials
   are fetched once at import time, not re-fetched per request.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache

import boto3
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


@lru_cache(maxsize=1)
def _database_url() -> str:
    explicit = os.environ.get("DATABASE_URL")
    if explicit:
        return explicit

    secret_arn = os.environ["DB_SECRET_ARN"]
    host = os.environ["DB_HOST"]
    port = os.environ.get("DB_PORT", "5432")
    name = os.environ.get("DB_NAME", "listings")

    client = boto3.client("secretsmanager")
    secret = json.loads(client.get_secret_value(SecretId=secret_arn)["SecretString"])
    username = secret["username"]
    password = secret["password"]
    return f"postgresql+psycopg2://{username}:{password}@{host}:{port}/{name}"


@lru_cache(maxsize=1)
def get_engine():
    url = _database_url()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, pool_pre_ping=True, connect_args=connect_args)


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker:
    return sessionmaker(bind=get_engine(), autoflush=False, autocommit=False)


def get_db() -> Session:
    db = _session_factory()()
    try:
        yield db
    finally:
        db.close()
