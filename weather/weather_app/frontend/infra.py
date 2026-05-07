from aws_cdk import Duration, RemovalPolicy
from constructs import Construct
import aws_cdk.aws_s3 as aws_s3
import aws_cdk.aws_s3_deployment as aws_s3_deployment
import aws_cdk.aws_cloudfront as aws_cloudfront
import aws_cdk.aws_cloudfront_origins as aws_cloudfront_origins


class Frontend(Construct):
    domain_name: str

    def __init__(
        self, scope: Construct, id: str, backend_endpoint: str, **kwargs
    ) -> None:
        super().__init__(scope, id, **kwargs)

        # THE STORAGE: Create the bucket that will host the static assets (HTML/JS/CSS).
        frontend_bucket = aws_s3.Bucket(
            self,
            "FrontendBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        # THE UPLOAD: This 'Atom' takes your local code and pushes it into the S3 bucket.
        # This happens during the 'cdk deploy' process.
        _ = aws_s3_deployment.BucketDeployment(
            self,
            "FrontendDeployment",
            sources=[aws_s3_deployment.Source.asset("weather_app/frontend/src")],
            destination_bucket=frontend_bucket,
        )

        # THE GATEKEEPER: Origin Access Control (OAC) ensures that users cannot
        # bypass CloudFront to talk to S3 directly. Only CloudFront is allowed in.
        s3_origin = aws_cloudfront_origins.S3BucketOrigin.with_origin_access_control(
            frontend_bucket,
            origin_access_levels=[
                aws_cloudfront.AccessLevel.READ,
                aws_cloudfront.AccessLevel.LIST,
            ],
        )

        # THE POLICY: Instructs CloudFront on how to handle metadata (like cookies)
        # when it passes a request from the user to the backend.
        origin_request_policy = aws_cloudfront.OriginRequestPolicy(
            self,
            "OriginRequestPolicy",
            cookie_behavior=aws_cloudfront.OriginRequestCookieBehavior.all(),
        )

        # THE AI CONNECTION: Here we 'consume' the backend_endpoint passed from the Stack.
        # We tell CloudFront that our API is an external 'HttpOrigin'.
        backend_origin = aws_cloudfront_origins.HttpOrigin(
            domain_name=backend_endpoint,
            read_timeout=Duration.seconds(60),
            keepalive_timeout=Duration.seconds(60),
            connection_timeout=Duration.seconds(10),
        )

        # THE SWITCHBOARD: The CloudFront Distribution is the main entry point.
        distribution = aws_cloudfront.Distribution(
            self,
            "Distribution",
            default_root_object="index.html",
            # DEFAULT BEHAVIOR: Any standard request goes to the S3 bucket (The UI).
            default_behavior=aws_cloudfront.BehaviorOptions(origin=s3_origin),
            # PATH ROUTING: Any request to '/chat' is rerouted to the Backend Lambda.
            additional_behaviors={
                "/chat": aws_cloudfront.BehaviorOptions(
                    origin=backend_origin,
                    origin_request_policy=origin_request_policy,
                    allowed_methods=aws_cloudfront.AllowedMethods.ALLOW_ALL,
                    # We disable caching so the AI's streaming response isn't saved.
                    cache_policy=aws_cloudfront.CachePolicy.CACHING_DISABLED,
                )
            },
        )

        # OUTPUT: Store the final URL so the Stack can display it to the user.
        self.domain_name = distribution.distribution_domain_name
