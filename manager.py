"""
manager.py - Business logic / service layer

Design choice: TaskManager is the single source of truth for in-memory
task state. It owns the list, enforces business rules, and delegates
persistence to a Storage object injected at construction time (dependency
injection). This makes the manager independently testable with a mock
storage object.
"""

from datetime import datetime
from typing import List, Optional

from task import Task
from storage import JSONStorage, StorageError


class TaskNotFoundError(Exception):
    """Raised when an operation targets a task ID that does not exist."""


class TaskManager:
    """
    Manages the collection of tasks: CRUD operations, filtering, sorting.

    All mutating methods save state to disk immediately so that no work is
    ever lost between operations.
    """

    def __init__(self, storage: Optional[JSONStorage] = None):
        # Allow injection of a custom storage (e.g., in-memory for tests)
        self._storage = storage or JSONStorage()
        self._tasks: List[Task] = []
        self._next_id: int = 1
        self._load()

    # ------------------------------------------------------------------
    # CRUD operations
    # ------------------------------------------------------------------

    def add_task(
        self,
        title: str,
        notes: str = "",
        priority: str = "medium",
        due_date: Optional[str] = None,
    ) -> Task:
        """Create a new task and persist it. Returns the created Task."""
        task = Task(
            task_id=self._next_id,
            title=title,
            notes=notes,
            priority=priority,
            due_date=due_date,
        )
        self._tasks.append(task)
        self._next_id += 1
        self._save()
        return task

    def remove_task(self, task_id: int) -> Task:
        """Delete a task by ID. Returns the removed Task."""
        task = self._get_or_raise(task_id)
        self._tasks.remove(task)
        self._save()
        return task

    def complete_task(self, task_id: int) -> Task:
        """Mark a task as completed. Idempotent (no error if already done)."""
        task = self._get_or_raise(task_id)
        if not task.completed:
            task.completed = True
            task.completed_at = datetime.now().isoformat(timespec="seconds")
            self._save()
        return task

    def uncomplete_task(self, task_id: int) -> Task:
        """Reopen a previously completed task."""
        task = self._get_or_raise(task_id)
        task.completed = False
        task.completed_at = None
        self._save()
        return task

    def edit_task(
        self,
        task_id: int,
        title: Optional[str] = None,
        notes: Optional[str] = None,
        priority: Optional[str] = None,
        due_date: Optional[str] = None,
    ) -> Task:
        """
        Update one or more fields of an existing task.
        Only non-None arguments are applied (partial update).
        """
        task = self._get_or_raise(task_id)

        if title is not None:
            if not title.strip():
                raise ValueError("Task title cannot be empty.")
            task.title = title.strip()

        if notes is not None:
            task.notes = notes.strip()

        if priority is not None:
            if priority not in Task.VALID_PRIORITIES:
                raise ValueError(
                    f"Invalid priority '{priority}'. "
                    f"Choose from: {', '.join(Task.VALID_PRIORITIES)}"
                )
            task.priority = priority

        if due_date is not None:
            if due_date == "":
                task.due_date = None  # Allow clearing the due date
            else:
                try:
                    datetime.strptime(due_date, "%Y-%m-%d")
                except ValueError:
                    raise ValueError(
                        f"Invalid due_date '{due_date}'. Expected format: YYYY-MM-DD"
                    )
                task.due_date = due_date

        self._save()
        return task

    def clear_completed(self) -> int:
        """Remove all completed tasks. Returns the number of tasks removed."""
        before = len(self._tasks)
        self._tasks = [t for t in self._tasks if not t.completed]
        removed = before - len(self._tasks)
        if removed:
            self._save()
        return removed

    # ------------------------------------------------------------------
    # Querying
    # ------------------------------------------------------------------

    def get_all(
        self,
        filter_status: str = "all",   # 'all' | 'pending' | 'completed'
        filter_priority: str = "all", # 'all' | 'low' | 'medium' | 'high'
        sort_by: str = "id",          # 'id' | 'priority' | 'due_date' | 'title'
    ) -> List[Task]:
        """
        Return tasks filtered and sorted according to the given parameters.

        Priority sort order: high > medium > low (most urgent first).
        """
        results = list(self._tasks)

        # --- Filter by completion status ---
        if filter_status == "pending":
            results = [t for t in results if not t.completed]
        elif filter_status == "completed":
            results = [t for t in results if t.completed]

        # --- Filter by priority ---
        if filter_priority != "all":
            results = [t for t in results if t.priority == filter_priority]

        # --- Sort ---
        priority_rank = {"high": 0, "medium": 1, "low": 2}
        if sort_by == "priority":
            results.sort(key=lambda t: (priority_rank[t.priority], t.task_id))
        elif sort_by == "due_date":
            # Tasks without a due date go to the end
            results.sort(
                key=lambda t: (t.due_date is None, t.due_date or "", t.task_id)
            )
        elif sort_by == "title":
            results.sort(key=lambda t: t.title.lower())
        else:  # default: by id
            results.sort(key=lambda t: t.task_id)

        return results

    def get_task(self, task_id: int) -> Task:
        """Return a single task by ID, or raise TaskNotFoundError."""
        return self._get_or_raise(task_id)

    def search(self, query: str) -> List[Task]:
        """Case-insensitive substring search across title and notes."""
        q = query.lower()
        return [t for t in self._tasks if q in t.title.lower() or q in t.notes.lower()]

    def stats(self) -> dict:
        """Return a summary dictionary of task counts."""
        total = len(self._tasks)
        completed = sum(1 for t in self._tasks if t.completed)
        overdue = sum(1 for t in self._tasks if t.is_overdue())
        return {
            "total": total,
            "completed": completed,
            "pending": total - completed,
            "overdue": overdue,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_or_raise(self, task_id: int) -> Task:
        for task in self._tasks:
            if task.task_id == task_id:
                return task
        raise TaskNotFoundError(f"No task found with ID {task_id}.")

    def _load(self) -> None:
        self._tasks, self._next_id = self._storage.load()

    def _save(self) -> None:
        self._storage.save(self._tasks, self._next_id)
