"""FastAPI search/API service on ECS Fargate behind an Application Load Balancer.

README frames this as the one service the frontend talks to directly (no
BFF, no Next.js) and it's meant to serve sustained request traffic, not
bursty invocations -- Fargate's steady-state capacity fits that better
than Lambda's per-invocation billing, the same cost logic the README
applies to ingestion workers (README > ECS vs Lambda), just pointed the
other way for an always-on API.

Uses ecs_patterns.ApplicationLoadBalancedFargateService, the L3 construct
the README's Tradeoffs section specifically calls out as a CDK advantage
over hand-wiring an ALB + target group + service in Terraform/HCL.
"""

from __future__ import annotations

import os

import aws_cdk as cdk
from aws_cdk import Duration
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecs as ecs
from aws_cdk import aws_ecs_patterns as ecs_patterns
from constructs import Construct

from .config import AppConfig

# Infra/infra/ -> Infra/ -> repo root
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
API_ASSET_DIR = os.path.join(_REPO_ROOT, "Backend", "BusinessLogic")


class ApiStack(cdk.Stack):
    """`image_asset_dir` (Backend/BusinessLogic) must provide a Dockerfile
    that builds and serves the FastAPI app (e.g.
    `uvicorn main:app --host 0.0.0.0 --port 8000`) with a GET
    `/health` route for the ALB target group's health check. As of this
    writing Backend/BusinessLogic is an empty placeholder, so `cdk synth`
    on this stack will fail until that Dockerfile exists -- expected,
    since this round of work is Infra-only.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: AppConfig,
        vpc: ec2.IVpc,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.config = config

        self.cluster = ecs.Cluster(self, "Cluster", vpc=vpc, cluster_name=f"{config.prefix}-cluster")

        self.service = ecs_patterns.ApplicationLoadBalancedFargateService(
            self,
            "ApiService",
            service_name=f"{config.prefix}-api",
            cluster=self.cluster,
            cpu=256,
            memory_limit_mib=512,
            desired_count=2,
            public_load_balancer=True,
            task_image_options=ecs_patterns.ApplicationLoadBalancedTaskImageOptions(
                image=ecs.ContainerImage.from_asset(API_ASSET_DIR),
                container_port=config.api_container_port,
                environment={"DB_NAME": config.db_name},
            ),
        )

        self.service.target_group.configure_health_check(
            path=config.api_health_check_path,
            healthy_http_codes="200",
        )

        scaling = self.service.service.auto_scale_task_count(min_capacity=1, max_capacity=4)
        scaling.scale_on_cpu_utilization(
            "CpuScaling",
            target_utilization_percent=60,
            scale_in_cooldown=Duration.seconds(60),
            scale_out_cooldown=Duration.seconds(60),
        )

        self.load_balancer_dns_output = cdk.CfnOutput(
            self, "LoadBalancerDnsName", value=self.service.load_balancer.load_balancer_dns_name
        )
