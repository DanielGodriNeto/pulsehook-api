"""HTTP middleware injecting correlation IDs, API version and timing headers."""

import time
from uuid import uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach X-Request-ID, X-API-Version and X-Process-Time-Ms headers to every response."""

    def __init__(self, app: ASGIApp, *, api_version: str) -> None:
        super().__init__(app)
        self._api_version = api_version

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id

        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-API-Version"] = self._api_version
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
        return response
