"""Unit tests for opaque Base64url cursor and offset pagination."""

import base64
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from pulsehook.core.pagination import (
    decode_cursor,
    encode_cursor,
    paginate_by_cursor,
    paginate_by_offset,
)
from pulsehook.domain.exceptions import InvalidCursorError


@dataclass(frozen=True)
class _SampleRecord:
    id: UUID
    created_at: datetime
    label: str


def test_cursor_round_trip() -> None:
    ts = datetime(2026, 12, 8, 12, 30, 0, tzinfo=UTC)
    item_id = uuid4()
    token = encode_cursor(ts, item_id)
    decoded = decode_cursor(token)

    assert decoded.created_at == ts
    assert decoded.id == item_id


@pytest.mark.parametrize(
    "bad_token",
    [
        "",
        "a" * 513,
        "!!!not-base64!!!",
        base64.urlsafe_b64encode(b"not-json").decode("ascii"),
        base64.urlsafe_b64encode(json.dumps([1, 2, 3]).encode("utf-8")).decode("ascii"),
        base64.urlsafe_b64encode(json.dumps({"ts": 123, "id": "abc"}).encode("utf-8")).decode(
            "ascii"
        ),
        base64.urlsafe_b64encode(
            json.dumps({"ts": "not-a-date", "id": str(uuid4())}).encode("utf-8")
        ).decode("ascii"),
        base64.urlsafe_b64encode(
            json.dumps({"ts": "2026-12-08T12:00:00Z", "id": "not-a-uuid"}).encode("utf-8")
        ).decode("ascii"),
    ],
)
def test_decode_invalid_cursor_raises(bad_token: str) -> None:
    with pytest.raises(InvalidCursorError):
        decode_cursor(bad_token)


def test_cursor_pagination_handles_identical_timestamps_deterministically() -> None:
    same_ts = datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)
    records = [
        _SampleRecord(id=UUID(int=i), created_at=same_ts, label=f"item-{i}") for i in range(1, 6)
    ]

    page1 = paginate_by_cursor(records, limit=2, cursor=None, mapper=lambda r: r.label)
    assert page1.items == ["item-5", "item-4"]
    assert page1.has_more is True
    assert page1.next_cursor is not None

    page2 = paginate_by_cursor(records, limit=2, cursor=page1.next_cursor, mapper=lambda r: r.label)
    assert page2.items == ["item-3", "item-2"]
    assert page2.has_more is True
    assert page2.next_cursor is not None

    page3 = paginate_by_cursor(records, limit=2, cursor=page2.next_cursor, mapper=lambda r: r.label)
    assert page3.items == ["item-1"]
    assert page3.has_more is False
    assert page3.next_cursor is None


def test_offset_pagination_navigation_flags() -> None:
    base = datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)
    records = [
        _SampleRecord(id=uuid4(), created_at=base + timedelta(seconds=i), label=f"r-{i}")
        for i in range(5)
    ]

    first = paginate_by_offset(records, limit=2, offset=0, mapper=lambda r: r.label)
    assert first.total == 5
    assert first.items == ["r-4", "r-3"]
    assert first.has_prev is False
    assert first.has_next is True

    middle = paginate_by_offset(records, limit=2, offset=2, mapper=lambda r: r.label)
    assert middle.items == ["r-2", "r-1"]
    assert middle.has_prev is True
    assert middle.has_next is True

    last = paginate_by_offset(records, limit=2, offset=4, mapper=lambda r: r.label)
    assert last.items == ["r-0"]
    assert last.has_prev is True
    assert last.has_next is False
