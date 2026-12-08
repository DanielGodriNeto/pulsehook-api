"""RFC 9457 Problem Details error schemas and FastAPI exception handlers."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from pulsehook.domain.exceptions import DomainError

PROBLEM_MEDIA_TYPE = "application/problem+json"


class FieldError(BaseModel):
    """Granular validation failure details for a single input field."""

    field: str = Field(examples=["body.title"])
    message: str = Field(examples=["String should have at least 1 character"])
    code: str = Field(examples=["string_too_short"])


class ProblemDetail(BaseModel):
    """RFC 9457 Problem Details payload returned on all 4xx/5xx responses."""

    type: str = Field(examples=["https://pulsehook.dev/problems/validation-error"])
    title: str = Field(examples=["Request validation failed"])
    status: int = Field(ge=400, le=599, examples=[422])
    detail: str = Field(examples=["One or more request fields failed validation."])
    instance: str = Field(examples=["/api/v1/tasks"])
    request_id: str | None = Field(default=None, examples=["7f2f6f0c-7c65-43f7-bf88-f123456789ab"])
    errors: list[FieldError] | None = Field(default=None)


def build_problem_responses(*status_codes: int) -> dict[int | str, dict[str, object]]:
    """Build OpenAPI response definitions declaring application/problem+json."""
    descriptions: dict[int, str] = {
        400: "Bad request or invalid pagination parameters (RFC 9457)",
        404: "Requested resource was not found (RFC 9457)",
        409: "Conflict or invalid domain state transition (RFC 9457)",
        422: "Payload or query validation failed (RFC 9457)",
    }
    responses: dict[int | str, dict[str, object]] = {}
    for code in status_codes:
        responses[code] = {
            "model": ProblemDetail,
            "description": descriptions.get(code, "Error response (RFC 9457)"),
            "content": {PROBLEM_MEDIA_TYPE: {}},
        }
    return responses


def _extract_request_id(request: Request) -> str | None:
    req_id: object = getattr(request.state, "request_id", None)
    return req_id if isinstance(req_id, str) else request.headers.get("X-Request-ID")


def _problem_json_response(
    *,
    request: Request,
    status_code: int,
    title: str,
    detail: str,
    type_uri: str,
    errors: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    problem = ProblemDetail(
        type=type_uri,
        title=title,
        status=status_code,
        detail=detail,
        instance=request.url.path,
        request_id=_extract_request_id(request),
        errors=errors,
    )
    return JSONResponse(
        status_code=status_code,
        content=problem.model_dump(exclude_none=True),
        media_type=PROBLEM_MEDIA_TYPE,
        headers=headers,
    )


async def _handle_domain_error(request: Request, exc: Exception) -> JSONResponse:
    domain_exc = exc if isinstance(exc, DomainError) else DomainError(str(exc))
    return _problem_json_response(
        request=request,
        status_code=domain_exc.status_code,
        title=domain_exc.title,
        detail=domain_exc.detail,
        type_uri=domain_exc.type_uri,
    )


async def _handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    field_errors: list[FieldError] = []
    if isinstance(exc, RequestValidationError):
        for raw_err in exc.errors():
            if not isinstance(raw_err, dict):
                continue
            raw_loc = raw_err.get("loc", ())
            loc_parts = (
                [str(part) for part in raw_loc] if isinstance(raw_loc, (list, tuple)) else []
            )
            field_errors.append(
                FieldError(
                    field=".".join(loc_parts) if loc_parts else "request",
                    message=str(raw_err.get("msg", "Invalid value")),
                    code=str(raw_err.get("type", "validation_error")),
                )
            )
    return _problem_json_response(
        request=request,
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        title="Request validation failed",
        detail="One or more request parameters or body fields failed validation.",
        type_uri="https://pulsehook.dev/problems/validation-error",
        errors=field_errors or None,
    )


async def _handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    http_exc = exc if isinstance(exc, StarletteHTTPException) else StarletteHTTPException(500)
    detail = http_exc.detail if isinstance(http_exc.detail, str) else "HTTP request error."
    title_map: dict[int, str] = {
        400: "Bad request",
        404: "Endpoint or resource not found",
        405: "Method not allowed",
        415: "Unsupported media type",
    }
    return _problem_json_response(
        request=request,
        status_code=http_exc.status_code,
        title=title_map.get(http_exc.status_code, "HTTP error"),
        detail=detail,
        type_uri=f"https://pulsehook.dev/problems/http-{http_exc.status_code}",
        headers=dict(http_exc.headers) if http_exc.headers else None,
    )


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    _ = exc
    return _problem_json_response(
        request=request,
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        title="Internal server error",
        detail="An unexpected internal error occurred.",
        type_uri="https://pulsehook.dev/problems/internal-error",
    )


def register_problem_handlers(app: FastAPI) -> None:
    """Attach RFC 9457 exception handlers to the FastAPI application."""
    app.add_exception_handler(DomainError, _handle_domain_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
    app.add_exception_handler(Exception, _handle_unexpected_error)
