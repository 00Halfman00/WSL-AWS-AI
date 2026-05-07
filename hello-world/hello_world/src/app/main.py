from fastapi import FastAPI
from fastapi.responses import StreamingResponse
import os
import uvicorn
from strands import Agent
from pydantic import BaseModel

model_id = os.getenv("MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0")

class ChatRequest(BaseModel):
    prompt: str = "How can I use curl to post a JSON object with a key 'prompt'?"

app = FastAPI()
agent = Agent(model=model_id)

# Called by the Lambda function to handle HTTP requests
@app.get("/")
async def root():
    return {"message": "Home Page"}



@app.get("/hello")
async def hello():
    prompt = "Say hello to the user."
    return StreamingResponse(generate_response(prompt), media_type="text/event-stream")



@app.post("/chat")
async def chat(request: ChatRequest):
    return StreamingResponse(generate_response(request.prompt), media_type="text/event-stream")

async def generate_response(prompt: str):
    try:
        async for event in agent.stream_async(prompt):
            if "data" in event:
                yield event["data"]
            elif "error" in event:
                yield f"error: {event['error']}"
            elif "end" in event:
                yield "end"
    except Exception as e:
        yield f"error: {e}"




if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)