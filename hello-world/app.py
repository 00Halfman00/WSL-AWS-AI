import os
import aws_cdk as cdk
from hello_world.stack import HelloWorldStack

app = cdk.App()

env = cdk.Environment(
    account=os.getenv("CDK_DEFAULT_ACCOUNT"),
    region=os.getenv("CDK_DEFAULT_REGION") or "us-west-2"
)
_ = HelloWorldStack(app, "HelloWorldStack", env=env)

app.synth()
