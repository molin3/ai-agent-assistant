import json
import logging
import os
import threading
import time
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from agent import create_agent, run_agent_stream
from tools import TOOL_INFO

load_dotenv()

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("ai-agent")

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")

app = FastAPI(title="AI Agent Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in ALLOWED_ORIGINS.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Thread-safe config storage
_config_lock = threading.Lock()
_config = {
    "agent": None,
    "api_configured": False,
}

# Rate limiting: max 10 requests per 60s per IP
_rate_lock = threading.Lock()
_rate_bucket: dict[str, list[float]] = {}
RATE_LIMIT = 10
RATE_WINDOW = 60


def check_rate_limit(ip: str) -> bool:
    now = time.time()
    with _rate_lock:
        timestamps = _rate_bucket.get(ip, [])
        timestamps = [t for t in timestamps if now - t < RATE_WINDOW]
        if len(timestamps) >= RATE_LIMIT:
            _rate_bucket[ip] = timestamps
            return False
        timestamps.append(now)
        _rate_bucket[ip] = timestamps
        return True


class ConfigRequest(BaseModel):
    api_key: str
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    search_provider: str = "tavily"
    search_api_key: str = ""


class ChatRequest(BaseModel):
    task: str


@app.post("/api/config")
def configure(req: ConfigRequest):
    global _config
    try:
        os.environ["SEARCH_PROVIDER"] = req.search_provider

        if req.search_api_key:
            if req.search_provider == "tavily":
                os.environ["TAVILY_API_KEY"] = req.search_api_key
            elif req.search_provider == "serper":
                os.environ["SERPER_API_KEY"] = req.search_api_key

        agent = create_agent(
            api_key=req.api_key,
            base_url=req.base_url,
            model=req.model,
        )
        with _config_lock:
            _config["agent"] = agent
            _config["api_configured"] = True

        logger.info(f"Agent configured: model={req.model}, search={req.search_provider}")
        return {"status": "ok"}
    except Exception as e:
        logger.error(f"Config failed: {e}")
        raise HTTPException(500, "Failed to configure agent")


@app.post("/api/chat")
def chat(req: ChatRequest, request: Request):
    with _config_lock:
        agent = _config.get("agent")
        configured = _config.get("api_configured", False)

    if not configured or agent is None:
        raise HTTPException(400, "请先配置API Key")

    if not req.task.strip():
        raise HTTPException(400, "任务不能为空")

    ip = request.client.host if request.client else "unknown"
    if not check_rate_limit(ip):
        raise HTTPException(429, "请求过于频繁，请稍后再试")

    logger.info(f"Task from {ip}: {req.task[:80]}")

    def generate():
        try:
            for event in run_agent_stream(agent, req.task):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            logger.error(f"Agent error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': 'An error occurred while processing your request'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/api/tools")
def list_tools():
    return {"tools": TOOL_INFO}


@app.get("/api/health")
def health():
    return {"status": "running"}


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
