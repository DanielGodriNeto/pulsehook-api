"""Dual pagination primitives: opaque Base64url keyset cursor and deterministic offset."""

import base64
import binascii
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Generic, Literal, Protocol, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

from pulsehook.domain.exceptions import InvalidCursorError

ItemT = TypeVar("ItemT")
RecordT = TypeVar("RecordT", bound="KeysetRecord")


class KeysetRecord(Protocol):
    """Minimal structural contract required for deterministic keyset pagination."""

    @property
    def created_at(self) -> datetime:
        """Record creation timestamp (UTC)."""

    @property
    def id(self) -> UUID:
        """Unique identifier tie-breaker."""


class PaginationMode(StrEnum):
    """Supported collection pagination strategies."""

    CURSOR = "cursor"
    OFFSET = "offset"


@dataclass(frozen=True, slots=True)
class CursorPayload:
    """Decoded keyset cursor position."""

    created_at: datetime
    id: UUID


class CursorPage(BaseModel, Generic[ItemT]):
    """Envelope returned by cursor-based pagination."""

    items: list[ItemT]
    limit: int = Field(ge=1, le=100)
    next_cursor: str | None = Field(default=None)
    has_more: bool
    pagination_mode: Literal["cursor"] = "cursor"


class OffsetPage(BaseModel, Generic[ItemT]):
    """Envelope returned by offset-based pagination."""

    items: list[ItemT]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
    has_next: bool
    has_prev: bool
    pagination_mode: Literal["offset"] = "offset"


def encode_cursor(created_at: datetime, item_id: UUID) -> str:
    """Encode a (created_at, id) keyset pair into an opaque URL-safe Base64 token."""
    utc_ts = created_at.astimezone(UTC) if created_at.tzinfo else created_at.replace(tzinfo=UTC)
    payload = json.dumps(
        {"ts": utc_ts.isoformat(), "id": str(item_id)},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(token: str) -> CursorPayload:
    """Decode and validate an opaque keyset pagination cursor."""
    if not token or len(token) > 512:
        raise InvalidCursorError("Cursor token is empty or exceeds maximum length.")

    padding = "=" * (-len(token) % 4)
    try:
        raw = base64.urlsafe_b64decode((token + padding).encode("ascii"))
        parsed_obj: object = json.loads(raw.decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidCursorError("Malformed pagination cursor.") from exc

    if not isinstance(parsed_obj, dict):
        raise InvalidCursorError("Invalid pagination cursor structure.")

    raw_ts = parsed_obj.get("ts")
    raw_id = parsed_obj.get("id")
    if not isinstance(raw_ts, str) or not isinstance(raw_id, str):
        raise InvalidCursorError("Pagination cursor is missing required fields.")

    try:
        parsed_ts = datetime.fromisoformat(raw_ts)
        if parsed_ts.tzinfo is None:
            parsed_ts = parsed_ts.replace(tzinfo=UTC)
        parsed_id = UUID(raw_id)
    except ValueError as exc:
        raise InvalidCursorError("Pagination cursor contains invalid timestamp or UUID.") from exc

    return CursorPayload(created_at=parsed_ts.astimezone(UTC), id=parsed_id)


def _keyset_sort_key(record: KeysetRecord) -> tuple[datetime, str]:
    ts = (
        record.created_at.astimezone(UTC)
        if record.created_at.tzinfo
        else record.created_at.replace(tzinfo=UTC)
    )
    return (ts, str(record.id))


def paginate_by_cursor(
    records: Sequence[RecordT],
    *,
    limit: int,
    cursor: str | None,
    mapper: Callable[[RecordT], ItemT],
) -> CursorPage[ItemT]:
    """Slice sorted records (DESC by created_at, id) using an opaque keyset cursor."""
    ordered = sorted(records, key=_keyset_sort_key, reverse=True)

    if cursor is not None:
        position = decode_cursor(cursor)
        cursor_key = (position.created_at, str(position.id))
        ordered = [item for item in ordered if _keyset_sort_key(item) < cursor_key]

    window = ordered[: limit + 1]
    has_more = len(window) > limit
    page_records = window[:limit]
    next_cursor = (
        encode_cursor(page_records[-1].created_at, page_records[-1].id)
        if has_more and page_records
        else None
    )

    return CursorPage(
        items=[mapper(item) for item in page_records],
        limit=limit,
        next_cursor=next_cursor,
        has_more=has_more,
    )


def paginate_by_offset(
    records: Sequence[RecordT],
    *,
    limit: int,
    offset: int,
    mapper: Callable[[RecordT], ItemT],
) -> OffsetPage[ItemT]:
    """Slice sorted records deterministically using offset and limit."""
    ordered = sorted(records, key=_keyset_sort_key, reverse=True)
    total = len(ordered)
    page_records = ordered[offset : offset + limit]

    return OffsetPage(
        items=[mapper(item) for item in page_records],
        total=total,
        limit=limit,
        offset=offset,
        has_next=(offset + limit) < total,
        has_prev=offset > 0 and total > 0,
    )
