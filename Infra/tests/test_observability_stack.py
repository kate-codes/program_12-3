"""Skipped without Docker: ObservabilityStack pulls in IngestionStack,
whose Lambda bundles pip dependencies via a Docker-based build step at
synth time (see test_ingestion_stack.py) -- ApiStack's own container
image asset doesn't need Docker until actual `cdk deploy`, but
IngestionStack's does, right here at synth.
"""

import shutil

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Template

from infra.api_stack import ApiStack
from infra.config import AppConfig
from infra.data_stack import DataStack
from infra.ingestion_stack import IngestionStack
from infra.network_stack import NetworkStack
from infra.observability_stack import ObservabilityStack

pytestmark = pytest.mark.skipif(shutil.which("docker") is None, reason="Docker is required to bundle the ingestion Lambda's pip dependencies at synth time.")


def _synth() -> Template:
    app = cdk.App()
    config = AppConfig(stage="test")
    network = NetworkStack(app, "TestNetwork", config=config)
    data = DataStack(app, "TestData", config=config, vpc=network.vpc)
    ingestion = IngestionStack(app, "TestIngestion", config=config, vpc=network.vpc)
    api = ApiStack(app, "TestApi", config=config, vpc=network.vpc)
    stack = ObservabilityStack(
        app,
        "TestObservability",
        config=config,
        data_stack=data,
        ingestion_stack=ingestion,
        api_stack=api,
    )
    return Template.from_stack(stack)


def test_dashboard_and_alarms_exist():
    template = _synth()
    template.resource_count_is("AWS::CloudWatch::Dashboard", 1)
    template.resource_count_is("AWS::CloudWatch::Alarm", 4)


def test_alarms_notify_the_sns_topic():
    template = _synth()
    template.resource_count_is("AWS::SNS::Topic", 1)
