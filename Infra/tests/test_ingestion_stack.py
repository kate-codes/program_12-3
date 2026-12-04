"""Skipped without Docker: IngestionStack's Lambda bundles
Backend/Ingest/requirements.txt into the zip via a Docker-based build
step (see ingestion_stack.py), and that bundling runs synchronously at
`cdk synth` time -- unlike ApiStack's container image asset, whose
actual `docker build` is deferred to `cdk deploy`'s asset-publishing
step, so ApiStack's tests don't need this guard.
"""

import shutil

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template

from infra.config import AppConfig
from infra.ingestion_stack import IngestionStack
from infra.network_stack import NetworkStack

pytestmark = pytest.mark.skipif(shutil.which("docker") is None, reason="Docker is required to bundle the Lambda's pip dependencies at synth time.")


def _synth() -> Template:
    app = cdk.App()
    config = AppConfig(stage="test")
    network = NetworkStack(app, "TestNetwork", config=config)
    stack = IngestionStack(app, "TestIngestion", config=config, vpc=network.vpc)
    return Template.from_stack(stack)


def test_queue_has_a_dead_letter_queue():
    template = _synth()
    template.resource_count_is("AWS::SQS::Queue", 2)
    template.has_resource_properties(
        "AWS::SQS::Queue",
        Match.object_like({"RedrivePolicy": Match.object_like({"maxReceiveCount": 5})}),
    )


def test_worker_is_a_python_lambda_wired_to_the_queue():
    template = _synth()
    template.has_resource_properties(
        "AWS::Lambda::Function",
        Match.object_like({"Handler": "handler.handler", "Runtime": "python3.12"}),
    )
    template.resource_count_is("AWS::Lambda::EventSourceMapping", 1)
