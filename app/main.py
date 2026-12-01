import logging
import time
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader

from pydantic import BaseModel, Field, field_validator
from pathlib import Path
from fastapi.responses import JSONResponse, FileResponse

from app.middleware.rate_limiter import is_rate_limited
from app.logging_config import setup_logging
from app.services.cache import get_cached_response, cache_response
from app.database import (
    init_db,
    save_request,
    get_recent_requests,
    get_usage_summary,
    get_request_usage
)
from app.services.groq_service import generate_response, check_ai_provider
from app.security import verify_api_key
from app.services.cost_calculator import calculate_cost
from datetime import datetime, timezone
from app.config import settings


app = FastAPI(title="AI Smart Gateway")

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)

setup_logging()
logger = logging.getLogger("gateway")

init_db()


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=settings.MAX_MESSAGE_LENGTH
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Message cannot be empty")

        return value


class ChatResponse(BaseModel):
    request_id: str
    reply: str
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float

UI_FILE = Path(__file__).resolve().parent.parent / "static" / "index.html"

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(UI_FILE)

@app.get("/ui", include_in_schema=False)
def ui():
    return FileResponse(UI_FILE)

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

@app.get("/health/ai")
def ai_health():
    try:
        check_ai_provider()

        return {
            "status": "healthy",
            "provider": "Groq",
            "message": "AI provider is reachable"
        }

    except Exception:
        logger.exception("AI provider health check failed")

        raise HTTPException(
            status_code=503,
            detail="AI provider is unavailable"
        )


@app.get("/v1/logs")
def logs(
    limit: int = 20,
    status: str = None,
    api_key: str = Depends(api_key_header)
):
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 100"
        )

    if status and status not in ["success", "error"]:
        raise HTTPException(
            status_code=400,
            detail="Status must be success or error"
        )

    records = get_recent_requests(limit, status)

    return {"logs": records}

@app.get("/v1/usage")
def usage(api_key: str = Depends(api_key_header)):
    return get_usage_summary()

@app.get("/v1/usage/{request_id}")
def request_usage(
    request_id: str,
    api_key: str = Depends(api_key_header)
):
    record = get_request_usage(request_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Request ID not found"
        )

    return record


@app.post("/v1/chat", response_model=ChatResponse)
def chat(
    request: Request,
    body: ChatRequest,
    api_key: str = Depends(api_key_header)
):
    request_id = request.state.request_id
    start_time = time.perf_counter()

    try:
        cached_reply = get_cached_response(body.message)

        if cached_reply is not None:
            reply = cached_reply
            prompt_tokens = 0
            completion_tokens = 0
            total_tokens = 0
            estimated_cost = 0.0
            cache_status = "hit"

        else:
            result = generate_response(body.message)

            reply = result["reply"]
            prompt_tokens = result["prompt_tokens"]
            completion_tokens = result["completion_tokens"]
            total_tokens = result["total_tokens"]

            estimated_cost = calculate_cost(
                prompt_tokens,
                completion_tokens
            )

            cache_response(body.message, reply)
            cache_status = "miss"

        latency_ms = round(
            (time.perf_counter() - start_time) * 1000, 2
        )

        save_request(
            request_id,
            body.message,
            latency_ms,
            "success",
            prompt_tokens,
            completion_tokens,
            total_tokens,
            estimated_cost
        )

        logger.info(
            "Request completed",
            extra={
                "request_id": request_id,
                "latency_ms": latency_ms,
                "status": "success",
                "cache": cache_status,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
                "estimated_cost": estimated_cost
            }
        )

        return ChatResponse(
            request_id=request_id,
            reply=reply,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost=estimated_cost
        )

    except Exception:
        latency_ms = round(
            (time.perf_counter() - start_time) * 1000, 2
        )

        save_request(
            request_id,
            body.message,
            latency_ms,
            "error"
        )

        logger.exception(
            "Request failed",
            extra={
                "request_id": request_id,
                "latency_ms": latency_ms,
                "status": "error"
            }
        )

        raise HTTPException(
            status_code=502,
            detail="AI provider request failed"
        )
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host

    if is_rate_limited(client_ip):
        return JSONResponse(
            status_code=429,
            content={"error": "Rate limit exceeded"}
        )

    return await call_next(request)


@app.middleware("http")
async def authentication_middleware(request: Request, call_next):
    if request.url.path in [
    "/",
    "/favicon.ico",
    "/ui",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/health",
    "/health/ai"
    ]:
        return await call_next(request)

    api_key = request.headers.get("X-API-Key")

    if not verify_api_key(api_key):
        return JSONResponse(
            status_code=401,
            content={"error": "Invalid or missing API key"}
        )

    return await call_next(request)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = str(uuid4())
    request.state.request_id = request_id

    response = await call_next(request)

    response.headers["X-Request-ID"] = request_id
    return response