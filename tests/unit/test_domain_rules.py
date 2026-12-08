"""Unit tests for domain state machine rules."""

import pytest

from pulsehook.domain.exceptions import InvalidStatusTransitionError
from pulsehook.domain.models import TaskStatus
from pulsehook.domain.rules import ALLOWED_TASK_TRANSITIONS, validate_task_transition


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (current, target)
        for current, targets in ALLOWED_TASK_TRANSITIONS.items()
        for target in targets
    ],
)
def test_allowed_task_transitions_succeed(current: TaskStatus, target: TaskStatus) -> None:
    validate_task_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TaskStatus.COMPLETED, TaskStatus.PENDING),
        (TaskStatus.COMPLETED, TaskStatus.CANCELLED),
        (TaskStatus.CANCELLED, TaskStatus.IN_PROGRESS),
        (TaskStatus.CANCELLED, TaskStatus.COMPLETED),
    ],
)
def test_disallowed_task_transitions_raise_conflict(
    current: TaskStatus,
    target: TaskStatus,
) -> None:
    with pytest.raises(InvalidStatusTransitionError) as exc_info:
        validate_task_transition(current, target)
    assert exc_info.value.status_code == 409
    assert current.value in exc_info.value.detail
    assert target.value in exc_info.value.detail
