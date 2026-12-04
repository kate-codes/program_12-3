"""Shared, environment-independent configuration for the program-12-3 CDK app.

Resource names fan out from APP_NAME/stage rather than being hardcoded per
stack, so NetworkStack/DataStack/IngestionStack/ApiStack/ObservabilityStack
all agree on naming without importing each other.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import aws_cdk as cdk

APP_NAME = "program-12-3"


@dataclass(frozen=True)
class AppConfig:
    stage: str
    app_name: str = APP_NAME
    db_name: str = "listings"
    ingestion_queue_name: str = "mls-raw-ingested"
    api_container_port: int = 8000
    api_health_check_path: str = "/health"

    @property
    def prefix(self) -> str:
        return f"{self.app_name}-{self.stage}"


def deploy_env() -> cdk.Environment:
    """Account/region from the ambient AWS CLI credentials.

    Deliberately not hardcoded -- whoever runs `cdk deploy` targets
    whatever account/region their configured AWS credentials point at.
    """
    return cdk.Environment(
        account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
        region=os.environ.get("CDK_DEFAULT_REGION", "us-east-1"),
    )
