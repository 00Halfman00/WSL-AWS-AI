from socket import timeout
from urllib import request
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from strands import Agent
from strands.session.s3_session_manager import S3SessionManager
import boto3
import json
import logging
import os
import uuid
import uvicorn

# imports needed to have the agent retrieve the weather
from strands import tool
import requests


# <-------------- PART 1: Logging Configuration -------------->

logging.getLogger("strands").setLevel(logging.WARNING)
logging.basicConfig(
    format="%(levelname)s | %(name)s | %(message)s", handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.info("Logger Initialized")


# <-------------- PART 2: Environment + AWS/Agent Configuration -------------->
#
# 2A) Load environment variables
model_id = os.environ.get("MODEL_ID", "global.anthropic.claude.haiku-4-5-20251001-v1:0")
state_bucket = os.environ.get("STATE_BUCKET", "")
state_prefix = os.environ.get("STATE_PREFIX", "sessions/")  # "subfolder" inside bucket
#
# 2B) Validate / normalize configuration
if not state_bucket:
    raise RuntimeError("STATE_BUCKET environment variable must be set.")
if state_prefix and not state_prefix.endswith("/"):
    state_prefix = f"{state_prefix}/"
#
# 2C) AWS SDK session (shared config/credentials/region)
boto_session = boto3.Session()

# <-------------- PART 3: Create custom tool/s for Agent -------------->


@tool(name="get_weather", description="Fetch the current weather for a city")
def get_weather(city: str) -> str:
    """
    Fetch current weather/termperature info using wttr.in for a given city.
    Args:
        city: The name of the city to check the weather (e.g., 'Chicago', 'London').
    """

    url = f"https://wttr.in/{city}?format=3&u"

    try:
        # use requests library to make live API calls
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        # clean up text for the LLM
        return response.text.strip()
    except requests.RequestException as e:
        return f"Error fetching weather: {e}"


# <-------------- PART 4: Helper functions -------------->
# 3A) Agent factory
def create_agent(session_id: str) -> Agent:
    session_manager_kwargs = {
        "session_id": session_id,
        "bucket": state_bucket,
        "boto_session": boto_session,
    }
    if state_prefix:
        session_manager_kwargs["prefix"] = state_prefix

    # This object is responsible for "hydrating" the agent. When you pass it a session_id and a bucket,
    # it goes to S3, finds the file associated with that session, and pulls the chat history into memory.
    session_manager = S3SessionManager(**session_manager_kwargs)
    # model: which bedrock model to use, session_manager: where to save and load the history of messages
    agent = Agent(model=model_id, session_manager=session_manager, tools=[get_weather])
    logger.info("Agent initialized for session %s", session_id)
    return agent


# 3B) HTTP handler: Streaming response generator
async def generate(agent: Agent, session_id: str, prompt: str, request: Request):
    try:
        async for event in agent.stream_async(prompt):
            # If a user closes their browser tab halfway through a long response, this line detects it and stops the loop.
            # Why it matters: In AWS, you often pay for compute time or tokens. There is no point in letting the agent continue "thinking" and "streaming" if no one is there to read it.
            if await request.is_disconnected():
                logger.info(
                    "Client disconnected before completion for session %s", session_id
                )
                break
            if "complete" in event:
                logger.info("Response generation complete")
            if "data" in event:
                yield f"data: {json.dumps(event['data'])}\n\n"

    except Exception as e:
        error_message = json.dumps({"error": str(e)})
        yield f"event: error\ndata: {error_message}\n\n"


# <-------------- PART 5: FastAPI App Configuration -------------->

app = FastAPI()


class ChatRequest(BaseModel):
    prompt: str


# Called by the Lambda Adapter to check liveness
@app.get("/")
async def root():
    return {"message": "Home Page"}


@app.get("/chat")
def chat_history(request: Request):
    # handles identity management, data retrieval, and data cleaning.
    # 1. Identity management: Get session ID from cookies
    session_id = request.cookies.get("session_id", str(uuid.uuid4()))
    agent = create_agent(session_id)

    # 2. Data retrieval: Filter messages to only include first text content
    filtered_messages = []
    for message in agent.messages:
        if (
            message.get("content")
            and len(message["content"]) > 0
            and "text" in message["content"][0]
        ):
            # 3. Data cleaning: Filter messages to only include first text content
            filtered_messages.append(
                {
                    "role": message["role"],
                    "content": [{"text": message["content"][0]["text"]}],
                }
            )
    # 4. Serialization: Convert messages to JSON
    response = Response(
        content=json.dumps({"messages": filtered_messages}),
        media_type="application/json",
    )
    # 5. Sticky session: Set session ID in cookies
    response.set_cookie(key="session_id", value=session_id)
    return response


@app.post("/chat")
async def chat(chat_request: ChatRequest, request: Request):
    session_id = request.cookies.get("session_id", str(uuid.uuid4()))
    agent = create_agent(session_id)
    response = StreamingResponse(
        generate(agent, session_id, chat_request.prompt, request),
        media_type="text/event-stream",
    )
    response.set_cookie(key="session_id", value=session_id)
    return response


# <-------------- PART 6: Main Function -------------->
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
