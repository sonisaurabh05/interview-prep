"""Stops oversized request bodies while they arrive, whatever Content-Length claims."""
from starlette.exceptions import HTTPException

MAX_JSON_BYTES = 256 * 1024


class BodyLimit:
    """Uploads (multipart) may use `max_upload_bytes`. Everything else is small JSON."""

    def __init__(self, app, max_upload_bytes: int):
        self.app = app
        self.max_upload_bytes = max_upload_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        is_upload = headers.get(b"content-type", b"").lower().startswith(b"multipart/form-data")
        limit = self.max_upload_bytes if is_upload else MAX_JSON_BYTES
        declared = headers.get(b"content-length", b"")
        received = int(declared) if declared.isdigit() else 0
        already_too_large, received = received > limit, 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            # FastAPI passes an HTTPException through, and turns any other error into a 400.
            if already_too_large or received > limit:
                raise HTTPException(413, "The request is too large")
            return message

        return await self.app(scope, limited_receive, send)
