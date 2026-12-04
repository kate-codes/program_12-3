import aws_cdk as cdk
from aws_cdk.assertions import Template

from infra.config import AppConfig
from infra.network_stack import NetworkStack


def _synth() -> Template:
    app = cdk.App()
    stack = NetworkStack(app, "TestNetwork", config=AppConfig(stage="test"))
    return Template.from_stack(stack)


def test_vpc_has_three_subnet_tiers_across_two_azs():
    template = _synth()
    template.resource_count_is("AWS::EC2::VPC", 1)
    template.resource_count_is("AWS::EC2::Subnet", 6)


def test_single_nat_gateway_for_prototype_cost():
    template = _synth()
    template.resource_count_is("AWS::EC2::NatGateway", 1)
