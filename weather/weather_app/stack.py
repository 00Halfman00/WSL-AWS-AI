import aws_cdk as cdk
from weather_app.backend.infra import Backend
from weather_app.frontend.infra import Frontend


class WeatherAppStack(cdk.Stack):
    def __init__(self, scope: cdk.App, id: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        # Instantiation: It brings the "blueprints" (the classes) into existence as real objects.
        backend = Backend(self, "Backend")
        # State Management: It holds the reference to the backend object so that its properties (like domain_name) can be accessed.
        # Inter-Construct Communication: It physically takes a piece of data out of the backend and "injects" it into the frontend.
        frontend = Frontend(self, "Frontend", backend_endpoint=backend.domain_name)

        _ = cdk.CfnOutput(
            self,
            "FrontendURL",
            value=f"https://{frontend.domain_name}",
            description="Frontend UI URL",
        )
