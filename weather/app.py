import os
import aws_cdk as cdk
from weather_app.stack import WeatherAppStack

app = cdk.App()


# env introduced a very important concept that builds on the "Stack" logic: The Environment (env).
# The Problem: By default, a CDK Stack is "environment-agnostic." It knows what to build but doesn't necessarily know where it’s going (which AWS Account or which Region).
# The Solution: By using os.getenv("CDK_DEFAULT_ACCOUNT"), you are telling the code: "Inherit the credentials and region from my current terminal session."
# Why it matters: This allows you to use the same "Blueprint" (your Python code) to deploy to different regions.
# You could deploy one instance of the WeatherAppStack to us-east-1 and another to us-west-2 just by changing your environment variables.
env = cdk.Environment(
    account=os.getenv("CDK_DEFAULT_ACCOUNT"), region=os.getenv("CDK_DEFAULT_REGION")
)

# 'weatherAppStack' is the name of the stack, and it will be used as the prefix for all resources created in this stack.
# 'weatherAppStack' is the id of the stack, and it will be used as the prefix for all resources created in this stack.
_ = WeatherAppStack(app, "WeatherAppStack", env=env)

app.synth()


"""
The Grand Finale (The root of the tree): 
    app.synth()

This is where the magic happens:
    Up until this line, you have just been creating Python objects. app.synth() (Synthesize) tells the CDK to:

1.  Traverse the Tree:
    It starts at the App, goes into the Weather stack, then into the Backend and Frontend constructs,
    and finally down to the individual resources (Lambda, S3, IAM).

2.  Resolve References:
    It looks at things like backend.domain_name and maps out how that data flows from one resource to another.

3.  Generate the Template:
    It "transpiles" all that Python logic into a massive CloudFormation YAML/JSON template.
"""


"""
Level           Component               Parent(Scope)       Responsibility

Root            cdk.App                 None                "The ""Project"" container; manages synthesis."
Branch          WeatherAppStack(Stack)  App                 "The ""Deployment"" unit; handles cross-construct wiring."
Leaf            Backend(Construct)      Stack               "The ""Business Logic"" unit; encapsulates S3/Lambda."
Leaf            Frontend(Construct)     Stack               "The ""User Interface"" unit; hosts the web app."
Atom            s3.Bucket               Backend             "The ""Physical Resource""; the actual storage in AWS."
Atom            lambda.Function         Backend             "The ""Physical Resource""; the actual compute in AWS."
Atom            s3.Bucket               Frontend            "The ""Physical Resource""; the actual storage in AWS."
Atom            cloudfront.Distribution Frontend            "The ""Physical Resource""; the actual CDN in AWS."

"""
