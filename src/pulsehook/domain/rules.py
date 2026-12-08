"""Pure domain rules and state machine transitions."""

from pulsehook.domain.exceptions import InvalidStatusTransitionError
from pulsehook.domain.models import TaskStatus

ALLOWED_TASK_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.PENDING: frozenset(
        {
            TaskStatus.PENDING,
            TaskStatus.IN_PROGRESS,
            TaskStatus.COMPLETED,
            TaskStatus.CANCELLED,
        }
    ),
    TaskStatus.IN_PROGRESS: frozenset(
        {
            TaskStatus.IN_PROGRESS,
            TaskStatus.PENDING,
            TaskStatus.COMPLETED,
            TaskStatus.CANCELLED,
        }
    ),
    TaskStatus.COMPLETED: frozenset(
        {
            TaskStatus.COMPLETED,
            TaskStatus.IN_PROGRESS,
        }
    ),
    TaskStatus.CANCELLED: frozenset(
        {
            TaskStatus.CANCELLED,
            TaskStatus.PENDING,
        }
    ),
}


def validate_task_transition(current: TaskStatus, target: TaskStatus) -> None:
    """Ensure a task status change obeys the domain state machine."""
    allowed = ALLOWED_TASK_TRANSITIONS[current]
    if target not in allowed:
        allowed_list = ", ".join(sorted(status.value for status in allowed))
        raise InvalidStatusTransitionError(
            f"Cannot transition task from '{current.value}' to '{target.value}'. "
            f"Allowed targets: {allowed_list}."
        )
