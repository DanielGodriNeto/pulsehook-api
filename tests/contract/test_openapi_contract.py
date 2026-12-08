"""Property-based OpenAPI contract tests powered by Schemathesis."""

from datetime import UTC, datetime
from uuid import uuid4

import schemathesis
from hypothesis import HealthCheck, settings

from pulsehook.core.config import Settings
from pulsehook.core.pagination import encode_cursor
from pulsehook.main import create_app

_app = create_app(Settings(environment="development"))
schema = schemathesis.openapi.from_asgi("/openapi.json", app=_app)


@schema.parametrize()
@settings(
    max_examples=8,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
def test_openapi_contract_compliance(case: schemathesis.Case) -> None:  # type: ignore[type-arg]
    """Fuzz every OpenAPI operation and assert status codes, headers and schemas."""
    if (
        case.meta is not None
        and case.meta.generation.mode == schemathesis.GenerationMode.POSITIVE
        and isinstance(case.query, dict)
    ):
        mode = case.query.get("pagination")
        if mode == "offset":
            case.query.pop("cursor", None)
        elif "offset" in case.query or "cursor" in case.query:
            case.query.pop("offset", None)
            if "cursor" in case.query:
                case.query["cursor"] = encode_cursor(datetime.now(UTC), uuid4())

    case.call_and_validate()
