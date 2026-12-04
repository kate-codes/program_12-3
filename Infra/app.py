#!/usr/bin/env python3
"""CDK entrypoint. `cdk deploy` here deploys the PipelineStack, which then
self-mutates and deploys AppStage (Network/Data/Ingestion/Api/Observability)
on every push to the configured branch -- see infra/pipeline_stack.py.
"""

import aws_cdk as cdk

from infra.config import deploy_env
from infra.pipeline_stack import PipelineStack

app = cdk.App()

PipelineStack(
    app,
    "Program123-Pipeline",
    env=deploy_env(),
)

app.synth()
