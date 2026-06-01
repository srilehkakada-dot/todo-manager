"""
task.py - Task data model

Design choice: Using a dataclass-style class to keep Task as a pure data
container with minimal logic. This separation makes serialization and
future migration (e.g., to a database) straightforward.
"""

from datetime import datetime
from typing import Optional


class Task:
    """
    Represents a single to-do item.

    Attributes:
        task_id  : Unique integer identifier assigned at creation.
        title    : Short description of the task (required).
        notes    : Optional longer description or context.
        priority : 'low', 'medium', or 'high' — used for display ordering.
        due_date : Optional ISO-format date string (YYYY-MM-DD).
        completed: Boolean flag; False until the user marks it done.
        created_at: ISO timestamp recorded automatically at creation.
        completed_at: ISO timestamp recorded when the task is completed.
    """

    VALID_PRIORITIES = ("low", "medium", "high")

    def __init__(
        self,
        task_id: int,
        title: str,
        notes: str = "",
        priority: str = "medium",
        due_date: Optional[str] = None,
    ):
        if not title or not title.strip():
            raise ValueError("Task title cannot be empty.")

        if priority not in self.VALID_PRIORITIES:
            raise ValueError(
                f"Invalid priority '{priority}'. "
                f"Choose from: {', '.join(self.VALID_PRIORITIES)}"
            )

        if due_date is not None:
            # Validate the date format early so we never store garbage.
            try:
                datetime.strptime(due_date, "%Y-%m-%d")
            except ValueError:
                raise ValueError(
                    f"Invalid due_date '{due_date}'. Expected format: YYYY-MM-DD"
                )

        self.task_id = task_id
        self.title = title.strip()
        self.notes = notes.strip()
        self.priority = priority
        self.due_date = due_date
        self.completed = False
        self.created_at = datetime.now().isoformat(timespec="seconds")
        self.completed_at: Optional[str] = None

    # ------------------------------------------------------------------
    # Serialisation helpers
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Convert the task to a plain dictionary for JSON persistence."""
        return {
            "task_id": self.task_id,
            "title": self.title,
            "notes": self.notes,
            "priority": self.priority,
            "due_date": self.due_date,
            "completed": self.completed,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        """
        Reconstruct a Task from a persisted dictionary.

        We bypass __init__ validation for completed/timestamps because
        those fields are managed internally and already validated when
        first created.
        """
        task = cls(
            task_id=data["task_id"],
            title=data["title"],
            notes=data.get("notes", ""),
            priority=data.get("priority", "medium"),
            due_date=data.get("due_date"),
        )
        # Restore runtime state that __init__ cannot set
        task.completed = data.get("completed", False)
        task.created_at = data.get("created_at", task.created_at)
        task.completed_at = data.get("completed_at")
        return task

    # ------------------------------------------------------------------
    # Display helpers
    # ------------------------------------------------------------------

    def is_overdue(self) -> bool:
        """Return True if the task has a due date that has passed and is not completed."""
        if not self.due_date or self.completed:
            return False
        return datetime.strptime(self.due_date, "%Y-%m-%d").date() < datetime.today().date()

    def __repr__(self) -> str:
        status = "✓" if self.completed else "○"
        return f"Task({self.task_id}, '{self.title}', {status}, {self.priority})"
