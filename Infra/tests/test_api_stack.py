"""Skipped until Backend/BusinessLogic has a Dockerfile: ApiStack builds a
container image asset from that directory, and an empty directory has
nothing for DockerImageAsset to build -- that's a real `cdk synth`
failure, not a test bug, so the skip documents the dependency rather than
hiding it.
"""

import os

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Template

from infra.api_stack import API_ASSET_DIR, ApiStack
from infra.config import AppConfig
from infra.network_stack import NetworkStack

pytestmark = pytest.mark.skipif(
    not os.path.exists(os.path.join(API_ASSET_DIR, "Dockerfile")),
    reason="Backend/BusinessLogic has no Dockerfile yet; ApiStack can't synth a container image asset until it does.",
)


def _synth() -> Template:
    app = cdk.App()
    config = AppConfig(stage="test")
    network = NetworkStack(app, "TestNetwork", config=config)
    stack = ApiStack(app, "TestApi", config=config, vpc=network.vpc)
    return Template.from_stack(stack)


def test_service_runs_behind_a_public_alb():
    template = _synth()
    template.resource_count_is("AWS::ECS::Service", 1)
    template.has_resource_properties(
        "AWS::ElasticLoadBalancingV2::LoadBalancer", {"Scheme": "internet-facing"}
    )


def test_health_check_path_matches_config():
    template = _synth()
    template.has_resource_properties(
        "AWS::ElasticLoadBalancingV2::TargetGroup",
        {"HealthCheckPath": AppConfig(stage="test").api_health_check_path},
    )
