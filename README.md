# ✅ To-Do List Manager

A clean, well-structured CLI to-do application written in pure Python (no third-party dependencies). Tasks are stored in a local JSON file and survive between sessions.

---

## Features

| Feature | Detail |
|---------|--------|
| **Add tasks** | Title, notes, priority (low/medium/high), due date |
| **List tasks** | Filter by status & priority; sort by ID, priority, due date, or title |
| **View** | Full-detail view of any single task |
| **Complete / Undo** | Mark done or reopen |
| **Edit** | Update any field interactively |
| **Remove** | Delete with confirmation prompt |
| **Search** | Case-insensitive substring search across title and notes |
| **Clear** | Bulk-remove all completed tasks |
| **Stats** | Total / pending / completed / overdue counts |
| **Colour output** | ANSI colours (auto-disabled if terminal doesn't support them) |
| **Atomic saves** | Data file written via temp-file + rename — no partial writes |

---

## Requirements

- Python **3.10+** (uses `tuple[…]` type hints and `match` compatibility)
- No third-party packages required

Verify your Python version:
```bash
python3 --version
```

---

## Installation & Running

```bash
# 1. Clone or unzip the project
unzip todo_manager.zip
cd todo_manager

# 2. Run directly
python3 main.py

# 3. Optional: use a custom data file path
python3 main.py --data /path/to/my_tasks.json
```

Data is saved automatically to `~/.todo_manager/tasks.json` (created on first run).

---

## Command Reference

| Command | Example | Description |
|---------|---------|-------------|
| `add` | `add` | Add a new task (interactive) |
| `list [options]` | `list -s pending -p high` | List tasks |
| `view <id>` | `view 3` | Show full task detail |
| `done <id>` | `done 2` | Mark task completed |
| `undo <id>` | `undo 2` | Reopen completed task |
| `edit <id>` | `edit 5` | Edit task (interactive) |
| `remove <id>` | `remove 4` | Delete task (with confirmation) |
| `search <query>` | `search meeting` | Search by title or notes |
| `clear` | `clear` | Remove all completed tasks |
| `stats` | `stats` | Summary statistics |
| `help` | `help` | Show command reference |
| `quit` | `quit` | Exit |

### `list` options

```
-s, --status    all | pending | completed   (default: all)
-p, --priority  all | low | medium | high   (default: all)
-o, --sort      id | priority | due_date | title  (default: id)
-n, --notes     Also show notes beneath each task
```

---

## Running Tests

The test suite has **zero external dependencies** and runs with the built-in `unittest` module:

```bash
# Using unittest directly
python3 tests/test_todo.py

# Using pytest (if installed)
pip install pytest
pytest tests/ -v
```

Expected output: ~35 tests, all passing.

### Test scenarios covered

| Area | Tests |
|------|-------|
| Task model validation | Empty/whitespace title, invalid priority, invalid date format |
| Serialisation | `to_dict` → `from_dict` round-trip preserves all fields |
| `is_overdue` | No due date, past date, future date, completed tasks |
| Manager: add | Returns Task, auto-increments ID |
| Manager: complete/undo | Sets/clears `completed_at`; idempotent |
| Manager: remove | Removes from list; raises on unknown ID |
| Manager: edit | Updates fields; rejects bad values |
| Manager: filter/sort | pending, completed, priority filter; title/priority/due-date sort |
| Manager: search | Title, notes, case-insensitive, no-match |
| Manager: clear | Removes only completed; returns count |
| Manager: stats | Correct counts |
| Persistence | Tasks survive across two manager instances sharing the same storage |

---

## Architecture

```
todo_manager/
├── main.py          # Entry point — wires storage → manager → CLI
├── task.py          # Task data model (creation, validation, serialisation)
├── storage.py       # JSON persistence with atomic writes
├── manager.py       # Business logic (CRUD, filtering, sorting)
├── cli.py           # REPL + command dispatcher
├── display.py       # All terminal output (colours, tables, banners)
├── validators.py    # Interactive prompts + input validation
└── tests/
    └── test_todo.py # Unit & integration tests (no external deps)
```

### Design decisions

1. **Layered architecture** — `task.py` ← `storage.py` ← `manager.py` ← `cli.py`. Each layer depends only on the one below it. The CLI never touches the filesystem; the manager never formats output.

2. **Dependency injection** — `TaskManager` accepts a `storage` object at construction time. Tests inject an in-memory stub, so the test suite runs with no filesystem I/O.

3. **Atomic writes** — `storage.py` writes to a temp file in the same directory and renames it over the target. On POSIX systems `rename()` is atomic, so a crash mid-write cannot corrupt the data file.

4. **Separation of concerns** — All terminal output is in `display.py`; all user-prompt logic is in `validators.py`. Changing the UI style requires editing exactly one file.

5. **Command dispatch table** — `cli.py` maps command strings to handler methods. Adding a new command means writing one `_cmd_*` method and one dict entry — no `if/elif` chain to maintain.

6. **Graceful degradation** — ANSI colour codes are auto-detected and stripped on terminals that don't support them (e.g. Windows CMD without Windows Terminal).

---

## Manual Test Walkthrough

```
> add
  Title (required): Buy groceries
  Notes (optional): Milk, eggs, bread
  Priority (low/medium/high) [medium]: high
  Due date [YYYY-MM-DD or leave blank]: 2025-12-01
  ✓ Task #1 'Buy groceries' added.

> add
  Title (required): Read Python docs
  ...

> list
> list -s pending -p high -o priority
> done 1
> undo 1
> edit 1
> search grocery
> view 1
> stats
> clear
> remove 2
> quit
```

---

## Data File Format

```json
{
  "next_id": 3,
  "tasks": [
    {
      "task_id": 1,
      "title": "Buy groceries",
      "notes": "Milk, eggs, bread",
      "priority": "high",
      "due_date": "2025-12-01",
      "completed": false,
      "created_at": "2025-05-28T14:30:00",
      "completed_at": null
    }
  ]
}
```
