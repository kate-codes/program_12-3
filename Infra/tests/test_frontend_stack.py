"""Skipped until Frontend/dist exists: FrontendStack deploys that
directory's contents to S3 as a CDK asset, and it's `npm run build`'s
output, not something checked into the repo -- the pipeline's synth step
builds it first (see pipeline_stack.py). The load balancer here is a
bare elbv2.ApplicationLoadBalancer rather than a full ApiStack, so this
test doesn't also inherit ApiStack's Dockerfile dependency.
"""

import os

import aws_cdk as cdk
import pytest
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk.assertions import Match, Template

from infra.config import AppConfig
from infra.frontend_stack import FRONTEND_BUILD_DIR, FrontendStack
from infra.network_stack import NetworkStack

pytestmark = pytest.mark.skipif(
    not os.path.isdir(FRONTEND_BUILD_DIR),
    reason="Frontend/dist doesn't exist yet -- it's `npm run build`'s output, not checked in.",
)


def _synth() -> Template:
    app = cdk.App()
    config = AppConfig(stage="test")
    network = NetworkStack(app, "TestNetwork", config=config)
    lb_stack = cdk.Stack(app, "TestLb")
    load_balancer = elbv2.ApplicationLoadBalancer(lb_stack, "Lb", vpc=network.vpc, internet_facing=True)
    stack = FrontendStack(app, "TestFrontend", config=config, load_balancer=load_balancer)
    return Template.from_stack(stack)


def test_site_bucket_blocks_public_access():
    template = _synth()
    template.has_resource_properties(
        "AWS::S3::Bucket",
        Match.object_like(
            {
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True,
                    "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True,
                    "RestrictPublicBuckets": True,
                }
            }
        ),
    )


def test_api_requests_are_proxied_to_the_load_balancer():
    template = _synth()
    template.has_resource_properties(
        "AWS::CloudFront::Distribution",
        Match.object_like(
            {
                "DistributionConfig": Match.object_like(
                    {
                        "CacheBehaviors": Match.array_with(
                            [Match.object_like({"PathPattern": "/api/*"})]
                        ),
                    }
                ),
            }
        ),
    )
