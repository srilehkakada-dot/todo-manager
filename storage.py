"""
storage.py - JSON file persistence layer

Design choice: All disk I/O is isolated here. The rest of the application
never touches the filesystem directly. This makes it trivial to swap the
backend (e.g., SQLite, a cloud API) without changing any other module.

File layout (tasks.json):
{
    "next_id": 5,
    "tasks": [ { ...task dict... }, ... ]
}
"""

import json
import os
import shutil
import tempfile
from typing import List

from task import Task


class StorageError(Exception):
    """Raised when the storage layer encounters an unrecoverable error."""


class JSONStorage:
    """
    Persists tasks to a local JSON file.

    Atomic writes (write → temp file → rename) ensure the data file is
    never left in a half-written state if the process is interrupted.
    """

    DEFAULT_PATH = os.path.join(os.path.expanduser("~"), ".todo_manager", "tasks.json")

    def __init__(self, filepath: str = DEFAULT_PATH):
        self.filepath = filepath
        self._ensure_directory()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def load(self) -> tuple[List[Task], int]:
        """
        Load all tasks and the next available ID from disk.

        Returns:
            (list_of_tasks, next_id)
        """
        if not os.path.exists(self.filepath):
            return [], 1  # Fresh start

        try:
            with open(self.filepath, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except json.JSONDecodeError as exc:
            raise StorageError(
                f"Data file is corrupted ({self.filepath}): {exc}\n"
                "Tip: delete or rename the file to start fresh."
            ) from exc
        except OSError as exc:
            raise StorageError(f"Cannot read data file: {exc}") from exc

        tasks = [Task.from_dict(t) for t in raw.get("tasks", [])]
        next_id = raw.get("next_id", len(tasks) + 1)
        return tasks, next_id

    def save(self, tasks: List[Task], next_id: int) -> None:
        """
        Persist the current task list and next_id to disk atomically.
        """
        payload = {
            "next_id": next_id,
            "tasks": [t.to_dict() for t in tasks],
        }
        self._atomic_write(json.dumps(payload, indent=2, ensure_ascii=False))

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _ensure_directory(self) -> None:
        """Create parent directories if they don't exist yet."""
        directory = os.path.dirname(self.filepath)
        try:
            os.makedirs(directory, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"Cannot create data directory '{directory}': {exc}") from exc

    def _atomic_write(self, content: str) -> None:
        """
        Write content to a temp file in the same directory, then rename.
        On POSIX systems rename() is atomic; on Windows it is best-effort.
        """
        directory = os.path.dirname(self.filepath)
        try:
            fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(content)
                shutil.move(tmp_path, self.filepath)
            except Exception:
                # Clean up the temp file on error
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
        except OSError as exc:
            raise StorageError(f"Cannot write data file: {exc}") from exc
