"""Multi-tenant data layer: Aurora PostgreSQL (Serverless v2).

CDK's job stops at provisioning the cluster. Enabling the PostGIS
extension and creating the raw_listings / canonical_properties /
property_source_links / source_trust schema (see README > Data Modeling
& Deduplication Strategy) is the Backend seed/migration script's job
(Alembic), run against the `DbEndpoint` / `DbSecretArn` outputs below --
infra provisions the database, migrations own the schema.
"""

from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import Duration, RemovalPolicy
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_rds as rds
from constructs import Construct

from .config import AppConfig


class DataStack(cdk.Stack):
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

        self.security_group = ec2.SecurityGroup(
            self,
            "DbSecurityGroup",
            vpc=vpc,
            description=f"Aurora PostgreSQL cluster for {config.prefix}",
            allow_all_outbound=False,
        )
        # Ingress by VPC CIDR, not by importing the worker's/API's security
        # group into an ingress rule here: a cross-stack SG-to-SG reference
        # from Data to Ingestion/Api, combined with Ingestion/Api importing
        # Data's secret the other way (grant_read), is a genuine CDK cyclic
        # stack dependency, not just a lint complaint -- `cdk synth` refuses
        # it outright. The isolated subnet has no route in from outside the
        # VPC anyway, so VPC-wide is the real exposure, not "anyone can
        # reach this."
        self.security_group.add_ingress_rule(
            ec2.Peer.ipv4(vpc.vpc_cidr_block),
            ec2.Port.tcp(5432),
            "Ingestion workers and the API service, anywhere in the VPC",
        )

        # Single-AZ, writer-only Serverless v2 cluster: cheapest shape that's
        # still real Postgres+PostGIS. Add a reader (rds.ClusterInstance.
        # serverless_v2(..., scale_with_writer=True)) once read traffic or
        # AZ failover actually matters.
        self.cluster = rds.DatabaseCluster(
            self,
            "Cluster",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_15_4
            ),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[self.security_group],
            writer=rds.ClusterInstance.serverless_v2("Writer"),
            serverless_v2_min_capacity=0.5,
            serverless_v2_max_capacity=4,
            default_database_name=config.db_name,
            credentials=rds.Credentials.from_generated_secret("postgres"),
            storage_encrypted=True,
            backup=rds.BackupProps(retention=Duration.days(7)),
            removal_policy=RemovalPolicy.SNAPSHOT,
        )

        cdk.CfnOutput(self, "DbEndpoint", value=self.cluster.cluster_endpoint.hostname)
        cdk.CfnOutput(self, "DbPort", value=str(self.cluster.cluster_endpoint.port))
        cdk.CfnOutput(self, "DbSecretArn", value=self.cluster.secret.secret_arn)
