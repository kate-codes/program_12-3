"""Self-mutating CI/CD pipeline (aws_cdk.pipelines.CodePipeline).

This is one of the three jobs the README assigns to CDK -- "a
self-mutating CI/CD pipeline (pipelines.CodePipeline), automated testing
hooks (ShellStep and aws-cdk-lib/assertions), and observability
constructs." This stack covers the first two; ObservabilityStack (wired
into AppStage) covers the third.

The pipeline runs `pytest` (the aws-cdk-lib/assertions tests under
tests/) as part of the synth step, so a stack that fails its own
assertions never reaches `cdk synth`/deploy, let alone a real account.

It also builds the React app (`npm run build`) before `cdk synth`, since
FrontendStack's S3 deployment asset is `Frontend/dist` -- CDK reads that
directory off disk at synth time, so it has to exist (and be current)
before CDK ever runs. This is also what makes "auto-deploy on merge to
main" true for the frontend without a separate GitHub Actions workflow:
the same push-to-main that redeploys the backend stacks rebuilds and
republishes the SPA, because it's all one pipeline run.

Source is a CodeStar Connection, which is what's recommended over the
older OAuth-token `gitHub()` source. `github_repo`/`github_branch`/
`codestar_connection_arn` are read from cdk.json context -- fill in the
real values (see Infra/README.md) once this repo has a GitHub remote and
a CodeStar connection; this stack can't guess them.
"""

from __future__ import annotations

import aws_cdk as cdk
from aws_cdk import pipelines
from constructs import Construct

from .app_stage import AppStage
from .config import APP_NAME, AppConfig


class PipelineStack(cdk.Stack):
    """Takes no `config` of its own -- the pipeline isn't an instance of any
    particular app stage, it's the thing that deploys stages. `Prototype`
    below is the only stage it deploys today; add more `pipeline.add_stage(
    AppStage(..., config=AppConfig(stage=...)))` calls here for a Staging/
    Production promotion chain once this needs one.
    """

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        github_repo = self.node.try_get_context("program-12-3:github_repo")
        github_branch = self.node.try_get_context("program-12-3:github_branch") or "main"
        connection_arn = self.node.try_get_context("program-12-3:codestar_connection_arn")

        source = pipelines.CodePipelineSource.connection(
            github_repo,
            github_branch,
            connection_arn=connection_arn,
        )

        synth_step = pipelines.ShellStep(
            "Synth",
            input=source,
            commands=[
                "pip install -r Infra/requirements-dev.txt",
                "pytest Infra/tests",
                "cd Frontend && npm ci && npm run build && cd ..",
                "cd Infra && cdk synth",
            ],
            primary_output_directory="Infra/cdk.out",
        )

        pipeline = pipelines.CodePipeline(
            self,
            "Pipeline",
            pipeline_name=f"{APP_NAME}-pipeline",
            self_mutation=True,
            synth=synth_step,
        )

        prototype = AppStage(
            self,
            "Prototype",
            config=AppConfig(stage="prototype"),
            env=cdk.Environment(account=self.account, region=self.region),
        )

        smoke_test = pipelines.ShellStep(
            "SmokeTest",
            commands=[
                # Direct to the ALB -- it has no TLS listener yet, just HTTP.
                'curl --fail "http://$API_DNS_NAME/health"',
                # Through CloudFront's /api/* proxy -- the actual frontend <-> backend link.
                'curl --fail "$SITE_URL/api/health"',
                'curl --fail "$SITE_URL"',
            ],
            env_from_cfn_outputs={
                "API_DNS_NAME": prototype.api_stack.load_balancer_dns_output,
                "SITE_URL": prototype.frontend_stack.site_url_output,
            },
        )

        pipeline.add_stage(prototype, post=[smoke_test])
