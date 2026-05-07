from aws_cdk import Duration, Fn, RemovalPolicy
from constructs import Construct
import aws_cdk.aws_iam as aws_iam
import aws_cdk.aws_lambda as aws_lambda
import aws_cdk.aws_s3 as aws_s3


# By inheriting from Construct, the Backend class gains all the behaviors of a CDK building block.
class Backend(Construct):
    endpoint: str
    domain_name: str

    # scope: This is the parent object (usually a Stack or another Construct) that will "contain" your backend.
    # id: This is a local identifier. The CDK uses this to generate unique CloudFormation logical IDs.
    # The Backend class is initialized with a scope and an id, and it will create a new AWS S3 bucket and a new AWS Lambda function.
    def __init__(self, scope: Construct, id: str) -> None:
        # call: This is the most critical line. It tells the base Construct class to initialize itself.
        # If you forget to call super().__init__, the Construct won't be properly initialized, and you'll likely encounter errors when trying to use it.
        super().__init__(scope, id)

        # By passing self, you are telling the Bucket: "Your parent is this Backend construct."
        # Path Resolution: The CDK now sees a hierarchy like this:  Stack -> Backend -> StateBucket. This helps the CDK resolve paths and dependencies correctly.
        state_bucket = aws_s3.Bucket(
            self,
            "StateBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        # By passing self, you are telling the Lambda function: "Your parent is this Backend construct."
        # Path Resolution: The CDK now sees a hierarchy like this:  Stack -> Backend -> WeatherBackend. This helps the CDK resolve paths and dependencies correctly.
        fn = aws_lambda.DockerImageFunction(
            self,
            "WeatherBackend",  # Construct ID; physical name is auto-generated (unique per stack)
            timeout=Duration.seconds(60),
            architecture=aws_lambda.Architecture.X86_64,
            code=aws_lambda.DockerImageCode.from_image_asset(
                directory="weather_app/backend/src", file="Dockerfile"
            ),
            environment={
                "MODEL_ID": "global.anthropic.claude-haiku-4-5-20251001-v1:0",
                "AWS_LWA_INVOKE_MODE": "response_stream",
                "STATE_BUCKET": state_bucket.bucket_name,
            },
        )

        # GRANT: This high-level method automatically creates an IAM Policy
        # allowing the Lambda to read/write to the S3 bucket and attaches it
        # to the Lambda's execution role.
        _ = state_bucket.grant_read_write(fn)

        # IDENTITY & ACCESS MANAGEMENT (IAM): Here we manually inject a policy
        # statement to give the Lambda permission to talk to AWS Bedrock.
        # This is necessary because the Lambda needs to invoke the LLM.
        fn.add_to_role_policy(
            aws_iam.PolicyStatement(
                effect=aws_iam.Effect.ALLOW,
                actions=[
                    "bedrock:InvokeModelWithResponseStream",
                    "bedrock:InvokeModel",
                ],
                resources=["*"],
            )
        )

        ## LAMBDA FUNCTION URL: This creates a built-in HTTP(S) endpoint for the Lambda.
        # It bypasses the need for an API Gateway, making it cheaper and simpler
        # for direct streaming responses.
        fn_url = fn.add_function_url(
            auth_type=aws_lambda.FunctionUrlAuthType.NONE,  # Publicly accessible (be careful!)
            invoke_mode=aws_lambda.InvokeMode.RESPONSE_STREAM,
            cors=aws_lambda.FunctionUrlCorsOptions(
                allowed_methods=[aws_lambda.HttpMethod.ALL],
                allowed_origins=[
                    "*"
                ],  # Allows web browsers to call this from any domain
            ),
        )

        # ATTRIBUTE ASSIGNMENT: We store the generated URL and domain on 'self'
        # so that other parts of the CDK app (like a frontend construct) can reference them later.
        self.endpoint = fn_url.url

        # STRING MANIPULATION: Uses CloudFormation 'Fn' (Intrinsic Functions)
        # to parse the URL string (e.g., "https://xyz.lambda-url.region.on.aws/")
        # and extract just the domain name for configuration purposes.
        self.domain_name = Fn.select(2, Fn.split("/", self.endpoint))


"""
Why This Matters
This "Scope" logic allows for Encapsulation.

Important Note:
Because the Lambda and Bucket are scoped to self (the Backend class), you can instantiate Backend multiple times in the same stack.
Because each instance of Backend has a different id, the children inside them will automatically receive unique names, preventing resource name collisions.

Summary Table: Parameter Roles
Parameter               Type                Purpose

scope                   Construct           The parent node in the tree (Where this construct lives).
id                      str                 The local name for this block (Must be unique within the scope).
self                    Backend             Used as the scope for internal resources (Bucket, Lambda) to make them children of the Backend.
"""


"""
Logical ID vs Physical Name

Resource    Logical ID (CDK)    Physical Name (AWS)
S3 Bucket   "StateBucket"       "Auto-generated (e.g., mystack-backend-statebucket-abc123)"
Lambda      "WeatherBackend"    Auto-generated from stack + logical ID (avoids cross-stack name clashes)
"""
