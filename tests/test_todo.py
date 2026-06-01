"""
tests/test_todo.py - Unit and integration tests for the To-Do Manager

Run with:
    python -m pytest tests/ -v
    # or without pytest:
    python tests/test_todo.py

Design choice: Tests use an in-memory storage stub instead of the real
JSONStorage, so they run fast, offline, and leave no files behind.
The stub satisfies the same interface as JSONStorage.
"""

import sys
import os
import unittest
from datetime import datetime, timedelta

# Ensure the parent directory is on the path so we can import our modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from task import Task
from manager import TaskManager, TaskNotFoundError


# ---------------------------------------------------------------------------
# In-memory storage stub
# ---------------------------------------------------------------------------

class _MemoryStorage:
    """Minimal in-memory storage that satisfies the JSONStorage interface."""

    def __init__(self):
        self._tasks = []
        self._next_id = 1

    def load(self):
        return list(self._tasks), self._next_id

    def save(self, tasks, next_id):
        self._tasks = [Task.from_dict(t.to_dict()) for t in tasks]
        self._next_id = next_id


def _make_manager() -> TaskManager:
    return TaskManager(storage=_MemoryStorage())


# ---------------------------------------------------------------------------
# Task model tests
# ---------------------------------------------------------------------------

class TestTaskModel(unittest.TestCase):

    def test_create_valid_task(self):
        t = Task(1, "Buy groceries")
        self.assertEqual(t.task_id, 1)
        self.assertEqual(t.title, "Buy groceries")
        self.assertEqual(t.priority, "medium")
        self.assertFalse(t.completed)
        self.assertIsNone(t.due_date)

    def test_title_stripped(self):
        t = Task(1, "  leading space  ")
        self.assertEqual(t.title, "leading space")

    def test_empty_title_raises(self):
        with self.assertRaises(ValueError):
            Task(1, "")

    def test_whitespace_only_title_raises(self):
        with self.assertRaises(ValueError):
            Task(1, "   ")

    def test_invalid_priority_raises(self):
        with self.assertRaises(ValueError):
            Task(1, "Buy milk", priority="urgent")

    def test_invalid_due_date_raises(self):
        with self.assertRaises(ValueError):
            Task(1, "Buy milk", due_date="31-12-2025")

    def test_valid_due_date(self):
        t = Task(1, "Pay bills", due_date="2025-12-31")
        self.assertEqual(t.due_date, "2025-12-31")

    def test_is_overdue_no_due_date(self):
        t = Task(1, "Task")
        self.assertFalse(t.is_overdue())

    def test_is_overdue_past_date(self):
        yesterday = (datetime.today() - timedelta(days=1)).strftime("%Y-%m-%d")
        t = Task(1, "Old task", due_date=yesterday)
        self.assertTrue(t.is_overdue())

    def test_is_overdue_future_date(self):
        tomorrow = (datetime.today() + timedelta(days=1)).strftime("%Y-%m-%d")
        t = Task(1, "Future task", due_date=tomorrow)
        self.assertFalse(t.is_overdue())

    def test_is_overdue_completed_never_overdue(self):
        yesterday = (datetime.today() - timedelta(days=1)).strftime("%Y-%m-%d")
        t = Task(1, "Done task", due_date=yesterday)
        t.completed = True
        self.assertFalse(t.is_overdue())

    def test_serialise_round_trip(self):
        original = Task(7, "Call dentist", notes="Thursday", priority="high", due_date="2025-06-01")
        restored = Task.from_dict(original.to_dict())
        self.assertEqual(original.task_id, restored.task_id)
        self.assertEqual(original.title, restored.title)
        self.assertEqual(original.notes, restored.notes)
        self.assertEqual(original.priority, restored.priority)
        self.assertEqual(original.due_date, restored.due_date)
        self.assertEqual(original.completed, restored.completed)


# ---------------------------------------------------------------------------
# TaskManager tests
# ---------------------------------------------------------------------------

class TestTaskManager(unittest.TestCase):

    def setUp(self):
        self.mgr = _make_manager()

    # --- add ---

    def test_add_task_returns_task(self):
        t = self.mgr.add_task("Walk the dog")
        self.assertIsInstance(t, Task)
        self.assertEqual(t.title, "Walk the dog")

    def test_add_increments_id(self):
        t1 = self.mgr.add_task("First")
        t2 = self.mgr.add_task("Second")
        self.assertEqual(t2.task_id, t1.task_id + 1)

    def test_add_multiple_tasks(self):
        for i in range(5):
            self.mgr.add_task(f"Task {i}")
        self.assertEqual(self.mgr.stats()["total"], 5)

    # --- complete / uncomplete ---

    def test_complete_task(self):
        t = self.mgr.add_task("Wash car")
        self.mgr.complete_task(t.task_id)
        done = self.mgr.get_task(t.task_id)
        self.assertTrue(done.completed)
        self.assertIsNotNone(done.completed_at)

    def test_complete_idempotent(self):
        t = self.mgr.add_task("Read book")
        self.mgr.complete_task(t.task_id)
        self.mgr.complete_task(t.task_id)  # Second call should not raise
        self.assertTrue(self.mgr.get_task(t.task_id).completed)

    def test_uncomplete_task(self):
        t = self.mgr.add_task("Go for run")
        self.mgr.complete_task(t.task_id)
        self.mgr.uncomplete_task(t.task_id)
        self.assertFalse(self.mgr.get_task(t.task_id).completed)
        self.assertIsNone(self.mgr.get_task(t.task_id).completed_at)

    # --- remove ---

    def test_remove_task(self):
        t = self.mgr.add_task("Temporary")
        self.mgr.remove_task(t.task_id)
        with self.assertRaises(TaskNotFoundError):
            self.mgr.get_task(t.task_id)

    def test_remove_nonexistent_raises(self):
        with self.assertRaises(TaskNotFoundError):
            self.mgr.remove_task(9999)

    # --- edit ---

    def test_edit_title(self):
        t = self.mgr.add_task("Old title")
        self.mgr.edit_task(t.task_id, title="New title")
        self.assertEqual(self.mgr.get_task(t.task_id).title, "New title")

    def test_edit_priority(self):
        t = self.mgr.add_task("Urgent thing")
        self.mgr.edit_task(t.task_id, priority="high")
        self.assertEqual(self.mgr.get_task(t.task_id).priority, "high")

    def test_edit_clear_due_date(self):
        t = self.mgr.add_task("Deadline task", due_date="2025-01-01")
        self.mgr.edit_task(t.task_id, due_date="")
        self.assertIsNone(self.mgr.get_task(t.task_id).due_date)

    def test_edit_invalid_priority_raises(self):
        t = self.mgr.add_task("Something")
        with self.assertRaises(ValueError):
            self.mgr.edit_task(t.task_id, priority="critical")

    def test_edit_empty_title_raises(self):
        t = self.mgr.add_task("Something")
        with self.assertRaises(ValueError):
            self.mgr.edit_task(t.task_id, title="   ")

    # --- get_all (filter/sort) ---

    def _populate(self):
        self.mgr.add_task("Alpha", priority="low")
        self.mgr.add_task("Beta",  priority="high", due_date="2025-03-01")
        t = self.mgr.add_task("Gamma", priority="medium")
        self.mgr.complete_task(t.task_id)

    def test_filter_pending(self):
        self._populate()
        tasks = self.mgr.get_all(filter_status="pending")
        self.assertTrue(all(not t.completed for t in tasks))
        self.assertEqual(len(tasks), 2)

    def test_filter_completed(self):
        self._populate()
        tasks = self.mgr.get_all(filter_status="completed")
        self.assertTrue(all(t.completed for t in tasks))
        self.assertEqual(len(tasks), 1)

    def test_filter_priority(self):
        self._populate()
        tasks = self.mgr.get_all(filter_priority="high")
        self.assertTrue(all(t.priority == "high" for t in tasks))

    def test_sort_by_priority(self):
        self._populate()
        tasks = self.mgr.get_all(sort_by="priority")
        self.assertEqual(tasks[0].priority, "high")

    def test_sort_by_title(self):
        self._populate()
        tasks = self.mgr.get_all(sort_by="title")
        titles = [t.title for t in tasks]
        self.assertEqual(titles, sorted(titles, key=str.lower))

    # --- search ---

    def test_search_by_title(self):
        self.mgr.add_task("Buy coffee")
        self.mgr.add_task("Buy milk")
        self.mgr.add_task("Walk dog")
        results = self.mgr.search("buy")
        self.assertEqual(len(results), 2)

    def test_search_by_notes(self):
        self.mgr.add_task("Call doctor", notes="Appointment at 3pm")
        results = self.mgr.search("appointment")
        self.assertEqual(len(results), 1)

    def test_search_no_match(self):
        self.mgr.add_task("Unrelated task")
        results = self.mgr.search("zzznomatch")
        self.assertEqual(len(results), 0)

    def test_search_case_insensitive(self):
        self.mgr.add_task("Read Python docs")
        results = self.mgr.search("PYTHON")
        self.assertEqual(len(results), 1)

    # --- clear_completed ---

    def test_clear_completed(self):
        t1 = self.mgr.add_task("One")
        t2 = self.mgr.add_task("Two")
        self.mgr.complete_task(t1.task_id)
        removed = self.mgr.clear_completed()
        self.assertEqual(removed, 1)
        self.assertEqual(self.mgr.stats()["total"], 1)

    def test_clear_completed_none(self):
        self.mgr.add_task("Pending task")
        removed = self.mgr.clear_completed()
        self.assertEqual(removed, 0)

    # --- stats ---

    def test_stats(self):
        self._populate()
        s = self.mgr.stats()
        self.assertEqual(s["total"], 3)
        self.assertEqual(s["completed"], 1)
        self.assertEqual(s["pending"], 2)

    # --- persistence (round-trip through storage stub) ---

    def test_tasks_persist_across_manager_instances(self):
        storage = _MemoryStorage()
        mgr1 = TaskManager(storage=storage)
        t = mgr1.add_task("Persisted task")

        mgr2 = TaskManager(storage=storage)
        loaded = mgr2.get_task(t.task_id)
        self.assertEqual(loaded.title, "Persisted task")


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite  = loader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
