"""Static hosting for the React (Vite) SPA: S3 (private, OAC) + CloudFront,
with the API proxied through the same distribution under `/api/*`.

Routing both the SPA and the API through one CloudFront distribution
means the browser only ever talks to one HTTPS origin
(`https://<id>.cloudfront.net`) -- the React app calls `fetch('/api/...')`
relative to its own origin. That sidesteps two problems a split-origin
setup would otherwise hit:

- CORS: same-origin, so there's no cross-origin fetch to configure headers
  for in the first place.
- Mixed content: the ALB has no TLS certificate of its own yet (that
  needs a custom domain + ACM cert), so a browser on an HTTPS page could
  not fetch an http:// API directly. CloudFront terminates HTTPS for the
  viewer and talks to the ALB over plain HTTP on CloudFront's backbone
  instead -- normal until the ALB gets its own cert.

CloudFront's distribution-wide `errorResponses` (the usual way to send
unknown SPA routes to index.html) would also rewrite a legitimate 404
from the API behind `/api/*` into the SPA shell -- there's no per-behavior
scoping for that setting. A CloudFront Function on the *default* behavior
only (`SpaUrlRewrite` below) does the same job without ever touching
`/api/*` requests.
"""

from __future__ import annotations

import os

import aws_cdk as cdk
from aws_cdk import RemovalPolicy
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as s3deploy
from constructs import Construct

from .config import AppConfig

# Infra/infra/ -> Infra/ -> repo root
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FRONTEND_BUILD_DIR = os.path.join(_REPO_ROOT, "Frontend", "dist")

_SPA_URL_REWRITE_JS = """
function handler(event) {
    var request = event.request;
    if (!request.uri.includes('.')) {
        request.uri = '/index.html';
    }
    return request;
}
"""


class FrontendStack(cdk.Stack):
    """`FRONTEND_BUILD_DIR` (Frontend/dist) must hold a built Vite app
    (`npm run build`'s output) before this stack can synth --
    pipeline_stack.py's synth step builds it first. As of this writing
    Frontend has no package.json/Vite scaffold yet, so `cdk synth` on
    this stack will fail until that exists -- expected, this round of
    work is Infra-only.
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        config: AppConfig,
        load_balancer: elbv2.IApplicationLoadBalancer,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.config = config

        self.bucket = s3.Bucket(
            self,
            "SiteBucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        spa_url_rewrite = cloudfront.Function(
            self,
            "SpaUrlRewrite",
            code=cloudfront.FunctionCode.from_inline(_SPA_URL_REWRITE_JS),
        )

        self.distribution = cloudfront.Distribution(
            self,
            "Distribution",
            comment=f"{config.prefix} frontend + API",
            default_root_object="index.html",
            price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(self.bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                function_associations=[
                    cloudfront.FunctionAssociation(
                        function=spa_url_rewrite,
                        event_type=cloudfront.FunctionEventType.VIEWER_REQUEST,
                    )
                ],
            ),
            additional_behaviors={
                # README's API is GET-only (no authN/Z, public read endpoints)
                # -- widen to ALLOW_ALL if/when the API grows write routes.
                "/api/*": cloudfront.BehaviorOptions(
                    origin=origins.LoadBalancerV2Origin(
                        load_balancer,
                        protocol_policy=cloudfront.OriginProtocolPolicy.HTTP_ONLY,
                    ),
                    viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                    allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD_OPTIONS,
                    cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
                    origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER,
                ),
            },
        )

        s3deploy.BucketDeployment(
            self,
            "DeploySite",
            sources=[s3deploy.Source.asset(FRONTEND_BUILD_DIR)],
            destination_bucket=self.bucket,
            distribution=self.distribution,
            distribution_paths=["/*"],
        )

        self.site_url_output = cdk.CfnOutput(
            self, "SiteUrl", value=f"https://{self.distribution.distribution_domain_name}"
        )
        cdk.CfnOutput(self, "DistributionId", value=self.distribution.distribution_id)
