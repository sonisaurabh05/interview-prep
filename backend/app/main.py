"""FastAPI application. Run it with: uvicorn app.main:app --reload --port 8000"""
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.body_limit import BodyLimit
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level, settings.log_json)
logger = logging.getLogger("app.request")

# Room for multipart framing on top of the largest permitted file.
MAX_BODY_BYTES = (max(settings.max_audio_mb, settings.max_resume_mb) + 1) * 1024 * 1024

app = FastAPI(
    title="Interview Prep API",
    version="1.0.0",
    description="Mock interviews, resume analysis and progress tracking. "
                "AI interviews and resume assessments use a language model once a key is set. "
                "Question bank interviews and resume scores follow fixed rules.",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)
register_error_handlers(app)
app.add_middleware(BodyLimit, max_upload_bytes=MAX_BODY_BYTES)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = uuid.uuid4().hex[:12]
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("unhandled_error", extra={"request_id": request_id, "path": request.url.path})
        response = JSONResponse(
            {"error": "Something went wrong on our side. Please try again.", "request_id": request_id}, 500)
    # Responses hold personal data, so browsers and proxies must not keep a copy.
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    logger.info("request", extra={
        "request_id": request_id, "method": request.method, "path": request.url.path,
        "status": response.status_code, "ms": round((time.perf_counter() - started) * 1000),
    })
    return response


# Added last so that it wraps everything, including error responses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition", "X-Request-ID"],
)

app.include_router(api_router)
