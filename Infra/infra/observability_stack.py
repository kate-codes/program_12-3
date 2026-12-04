"""Basic CloudWatch observability: one dashboard, a handful of alarms -> SNS.

The README names `aws-cloudwatch` observability constructs as one of
CDK's three jobs alongside IaC and CI/CD, and separately flags that
production readiness means "put some monitoring in here so that we can
identify whether any of the processes here would be better on ECS than
Lambda." The worker duration/throttle widgets below are exactly the data
that decision would be made from -- this stack surfaces it, it doesn't
act on it.

Deliberately kept small for a prototype: one queue-depth signal per
ingestion path, one error-rate signal per compute target, one latency/
error signal for the API, one capacity signal for the database. Add
per-tenant or per-field-conflict metrics once the ingestion pipeline and
`field_conflicts` table (README > Future Work) actually exist.
"""

from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import Duration
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as cw_actions
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_sns as sns
from constructs import Construct

from .api_stack import ApiStack
from .config import AppConfig
from .data_stack import DataStack
from .ingestion_stack import IngestionStack


class ObservabilityStack(cdk.Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: AppConfig,
        data_stack: DataStack,
        ingestion_stack: IngestionStack,
        api_stack: ApiStack,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.alarm_topic = sns.Topic(self, "AlarmTopic", topic_name=f"{config.prefix}-alerts")
        alarm_action = cw_actions.SnsAction(self.alarm_topic)

        worker = ingestion_stack.worker
        dlq = ingestion_stack.dead_letter_queue
        queue = ingestion_stack.queue
        cluster = data_stack.cluster
        target_group = api_stack.service.target_group

        dlq_depth = dlq.metric_approximate_number_of_messages_visible(period=Duration.minutes(5))
        queue_age = queue.metric_approximate_age_of_oldest_message(period=Duration.minutes(5))
        worker_errors = worker.metric_errors(period=Duration.minutes(5))
        worker_duration = worker.metric_duration(period=Duration.minutes(5))
        api_5xx = target_group.metrics.http_code_target(
            elbv2.HttpCodeTarget.TARGET_5XX_COUNT, period=Duration.minutes(5), statistic="Sum"
        )
        api_latency = target_group.metrics.target_response_time(period=Duration.minutes(5))
        db_cpu = cluster.metric_cpu_utilization(period=Duration.minutes(5))
        db_connections = cluster.metric_database_connections(period=Duration.minutes(5))

        cloudwatch.Alarm(
            self,
            "DeadLetterQueueAlarm",
            alarm_name=f"{config.prefix}-ingestion-dlq-not-empty",
            alarm_description="Malformed/poison MLS feed payloads landed in the DLQ instead of a worker.",
            metric=dlq_depth,
            threshold=0,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            evaluation_periods=1,
        ).add_alarm_action(alarm_action)

        cloudwatch.Alarm(
            self,
            "WorkerErrorsAlarm",
            alarm_name=f"{config.prefix}-ingestion-worker-errors",
            metric=worker_errors,
            threshold=5,
            evaluation_periods=1,
        ).add_alarm_action(alarm_action)

        cloudwatch.Alarm(
            self,
            "Api5xxAlarm",
            alarm_name=f"{config.prefix}-api-5xx",
            metric=api_5xx,
            threshold=5,
            evaluation_periods=2,
        ).add_alarm_action(alarm_action)

        cloudwatch.Alarm(
            self,
            "DbCpuAlarm",
            alarm_name=f"{config.prefix}-db-cpu-high",
            metric=db_cpu,
            threshold=80,
            evaluation_periods=3,
        ).add_alarm_action(alarm_action)

        dashboard = cloudwatch.Dashboard(self, "Dashboard", dashboard_name=f"{config.prefix}-overview")
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="Ingestion queue",
                left=[queue.metric_approximate_number_of_messages_visible(period=Duration.minutes(5))],
                right=[queue_age],
            ),
            cloudwatch.GraphWidget(
                title="Ingestion dead-letter queue",
                left=[dlq_depth],
            ),
            cloudwatch.GraphWidget(
                title="Ingestion worker (Lambda)",
                left=[worker_errors, worker.metric_throttles(period=Duration.minutes(5))],
                right=[worker_duration],
            ),
        )
        dashboard.add_widgets(
            cloudwatch.GraphWidget(
                title="API (ALB target group)",
                left=[api_5xx, target_group.metrics.healthy_host_count(period=Duration.minutes(5))],
                right=[api_latency],
            ),
            cloudwatch.GraphWidget(
                title="Database (Aurora Serverless v2)",
                left=[db_cpu, db_connections],
                right=[cluster.metric_serverless_database_capacity(period=Duration.minutes(5))],
            ),
        )

        cdk.CfnOutput(self, "AlarmTopicArn", value=self.alarm_topic.topic_arn)
