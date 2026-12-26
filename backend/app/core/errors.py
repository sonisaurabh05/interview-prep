"""One error shape for the whole API: {"error": str, "fields"?: {name: message}}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """An expected failure whose message is safe to show to the user."""

    def __init__(self, status_code: int, message: str, headers: dict[str, str] | None = None,
                 field: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.headers = headers
        self.field = field


def not_found(what: str) -> AppError:
    return AppError(404, f"{what} not found")


def _clean(message: str) -> str:
    return message.removeprefix("Value error, ")


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        body = {"error": exc.message}
        if exc.field:
            body["fields"] = {exc.field: exc.message}
        return JSONResponse(body, exc.status_code, headers=exc.headers)

    @app.exception_handler(HTTPException)
    async def _http_error(_: Request, exc: HTTPException):
        return JSONResponse({"error": str(exc.detail)}, exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        # Input values are deliberately left out: they can contain passwords.
        errors = exc.errors()
        if any(err["loc"][0] == "path" for err in errors):
            return JSONResponse({"error": "Not found"}, 404)  # /interviews/abc is a wrong address
        if any(err["type"] == "json_invalid" for err in errors):
            return JSONResponse({"error": "The request is not valid JSON"}, 400)
        fields = {}
        for err in errors:
            path = [str(p) for p in err["loc"] if p not in ("body", "query", "path", "form")]
            fields.setdefault(".".join(path) or "request", _clean(err["msg"]))
        name, message = next(iter(fields.items()))
        summary = message if name == "request" else f"{name.replace('_', ' ').capitalize()}: {message}"
        return JSONResponse({"error": summary, "fields": fields}, 422)
