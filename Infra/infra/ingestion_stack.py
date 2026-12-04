"""Event-driven ingestion pipeline: mls.raw.ingested queue + Lambda workers.

README: "initially let's put all the compute on Lambda for this layer
though just to get the prototype up" -- so validation, address/unit
normalization, geospatial/fuzzy dedup, and attribute enrichment all run
in one worker Lambda for now, rather than splitting across Lambda/ECS by
step. ObservabilityStack's worker duration/throttle widgets are what that
Lambda-vs-ECS call (README > ECS vs Lambda) would be revisited from later
-- nothing here does that automatically.

Queue choice: SQS, not Kafka/MSK. The README's diagram allows either; SQS
is the AWS-native, zero-cluster-to-run option appropriate for a
single-queue prototype. Revisit MSK if/when multiple consumer groups or
replay-from-offset needs show up.
"""

from __future__ import annotations

import os

import aws_cdk as cdk
from aws_cdk import Duration
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_event_sources as lambda_event_sources
from aws_cdk import aws_sqs as sqs
from constructs import Construct

from .config import AppConfig

# Infra/infra/ -> Infra/ -> repo root
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INGEST_ASSET_DIR = os.path.join(_REPO_ROOT, "Backend", "Ingest")


class IngestionStack(cdk.Stack):
    """Backend/Ingest has a real `handler.py` (`handler(event, context)`)
    plus a `requirements.txt` (pg8000, boto3) -- pip dependencies in a
    Lambda zip need installing into the package at build time, which is
    what the Docker-based `bundling=` below does. That means `cdk synth`
    on this stack now needs Docker, the same requirement ApiStack already
    has for its container image asset.

    `exclude=` keeps `scripts/` (a dev-only SQS publisher, see
    Backend/Ingest/scripts/publish_sample_events.py) and `tests/` out of
    the deployed zip -- neither is needed at runtime.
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

        self.dead_letter_queue = sqs.Queue(
            self,
            "DeadLetterQueue",
            queue_name=f"{config.ingestion_queue_name}-dlq",
            retention_period=Duration.days(14),
        )

        self.queue = sqs.Queue(
            self,
            "RawIngestedQueue",
            queue_name=config.ingestion_queue_name,
            # >= 6x the worker timeout, per SQS/Lambda event-source guidance.
            visibility_timeout=Duration.minutes(5 * 6),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=5,
                queue=self.dead_letter_queue,
            ),
        )

        self.worker_security_group = ec2.SecurityGroup(
            self,
            "WorkerSecurityGroup",
            vpc=vpc,
            description="Ingestion worker Lambda (validate/normalize/dedupe/enrich)",
        )

        self.worker = lambda_.Function(
            self,
            "IngestionWorker",
            function_name=f"{config.prefix}-ingestion-worker",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.handler",
            code=lambda_.Code.from_asset(
                INGEST_ASSET_DIR,
                exclude=["tests", "scripts", "requirements-dev.txt", "__pycache__", "*.pyc"],
                bundling=cdk.BundlingOptions(
                    image=lambda_.Runtime.PYTHON_3_12.bundling_image,
                    command=[
                        "bash",
                        "-c",
                        "pip install -r requirements.txt -t /asset-output && cp -au . /asset-output",
                    ],
                ),
            ),
            timeout=Duration.minutes(5),
            memory_size=512,
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            security_groups=[self.worker_security_group],
            environment={
                "DEAD_LETTER_QUEUE_URL": self.dead_letter_queue.queue_url,
            },
        )

        self.worker.add_event_source(
            lambda_event_sources.SqsEventSource(
                self.queue,
                batch_size=10,
                max_batching_window=Duration.seconds(30),
                report_batch_item_failures=True,
            )
        )

        cdk.CfnOutput(self, "QueueUrl", value=self.queue.queue_url)
        cdk.CfnOutput(self, "DeadLetterQueueUrl", value=self.dead_letter_queue.queue_url)
