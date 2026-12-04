import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

from infra.config import AppConfig
from infra.data_stack import DataStack
from infra.network_stack import NetworkStack


def _synth() -> Template:
    app = cdk.App()
    config = AppConfig(stage="test")
    network = NetworkStack(app, "TestNetwork", config=config)
    stack = DataStack(app, "TestData", config=config, vpc=network.vpc)
    return Template.from_stack(stack)


def test_cluster_is_aurora_postgres_serverless_v2():
    template = _synth()
    template.has_resource_properties(
        "AWS::RDS::DBCluster",
        Match.object_like(
            {
                "Engine": "aurora-postgresql",
                "ServerlessV2ScalingConfiguration": Match.object_like(
                    {"MinCapacity": 0.5, "MaxCapacity": 4}
                ),
            }
        ),
    )


def test_storage_is_encrypted():
    template = _synth()
    template.has_resource_properties("AWS::RDS::DBCluster", Match.object_like({"StorageEncrypted": True}))


def test_credentials_stored_in_secrets_manager():
    template = _synth()
    template.resource_count_is("AWS::SecretsManager::Secret", 1)
