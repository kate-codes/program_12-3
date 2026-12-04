"""Groups the five stacks into one deployable environment (e.g. "Prototype").

Wiring that needs two stacks to already exist -- DB credentials handed to
consumers -- happens here rather than inside the individual stacks, so
IngestionStack/ApiStack don't need to import each other. It only ever
flows Ingestion/Api -> Data (consumers importing the secret), never the
reverse: Data granting network access by importing *their* security
groups would close the loop into a cyclic stack dependency, which is why
DataStack opens its port by VPC CIDR instead (see data_stack.py).
"""

from __future__ import annotations

import aws_cdk as cdk
from constructs import Construct

from .api_stack import ApiStack
from .config import AppConfig
from .data_stack import DataStack
from .frontend_stack import FrontendStack
from .ingestion_stack import IngestionStack
from .network_stack import NetworkStack
from .observability_stack import ObservabilityStack


class AppStage(cdk.Stage):
    def __init__(self, scope: Construct, construct_id: str, *, config: AppConfig, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        network = NetworkStack(self, "Network", config=config)

        data = DataStack(self, "Data", config=config, vpc=network.vpc)

        ingestion = IngestionStack(self, "Ingestion", config=config, vpc=network.vpc)
        data.cluster.secret.grant_read(ingestion.worker)
        ingestion.worker.add_environment("DB_SECRET_ARN", data.cluster.secret.secret_arn)
        ingestion.worker.add_environment("DB_HOST", data.cluster.cluster_endpoint.hostname)
        ingestion.worker.add_environment("DB_PORT", str(data.cluster.cluster_endpoint.port))
        ingestion.worker.add_environment("DB_NAME", config.db_name)

        self.api_stack = api = ApiStack(self, "Api", config=config, vpc=network.vpc)
        data.cluster.secret.grant_read(api.service.task_definition.task_role)
        api_container = api.service.task_definition.default_container
        api_container.add_environment("DB_HOST", data.cluster.cluster_endpoint.hostname)
        api_container.add_environment("DB_PORT", str(data.cluster.cluster_endpoint.port))
        api_container.add_environment("DB_SECRET_ARN", data.cluster.secret.secret_arn)

        self.frontend_stack = FrontendStack(
            self,
            "Frontend",
            config=config,
            load_balancer=api.service.load_balancer,
        )

        ObservabilityStack(
            self,
            "Observability",
            config=config,
            data_stack=data,
            ingestion_stack=ingestion,
            api_stack=api,
        )
