"""Domain exceptions mapped cleanly to RFC 9457 Problem Details."""


class DomainError(Exception):
    """Base exception for business rule and contract violations."""

    status_code: int = 400
    title: str = "Domain rule violation"
    type_uri: str = "https://pulsehook.dev/problems/domain-error"

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class ResourceNotFoundError(DomainError):
    """Raised when a requested task or webhook does not exist."""

    status_code = 404
    title = "Resource not found"
    type_uri = "https://pulsehook.dev/problems/resource-not-found"


class InvalidCursorError(DomainError):
    """Raised when an opaque pagination cursor cannot be decoded or validated."""

    status_code = 400
    title = "Invalid pagination cursor"
    type_uri = "https://pulsehook.dev/problems/invalid-cursor"


class InvalidPaginationError(DomainError):
    """Raised when conflicting pagination parameters are supplied."""

    status_code = 400
    title = "Invalid pagination parameters"
    type_uri = "https://pulsehook.dev/problems/invalid-pagination"


class InvalidStatusTransitionError(DomainError):
    """Raised when a task state transition violates the workflow state machine."""

    status_code = 409
    title = "Invalid task status transition"
    type_uri = "https://pulsehook.dev/problems/invalid-status-transition"


class ConflictError(DomainError):
    """Raised when a unique constraint or resource conflict occurs."""

    status_code = 409
    title = "Resource conflict"
    type_uri = "https://pulsehook.dev/problems/resource-conflict"
