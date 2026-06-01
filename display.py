"""
display.py - Terminal rendering helpers

Design choice: All console output goes through this module so that
colours, table widths, and formatting are defined in one place. If the
terminal doesn't support ANSI codes, we degrade gracefully via the
ColourCode.strip() path (see _c()).
"""

import os
import sys
from typing import List

from task import Task


# ---------------------------------------------------------------------------
# ANSI colour helpers
# ---------------------------------------------------------------------------

class ColourCode:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    DIM    = "\033[2m"
    RED    = "\033[91m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    BLUE   = "\033[94m"
    CYAN   = "\033[96m"
    WHITE  = "\033[97m"
    GREY   = "\033[90m"


def _supports_colour() -> bool:
    """Return True if the terminal likely supports ANSI escape codes."""
    if os.environ.get("NO_COLOR"):
        return False
    if sys.platform == "win32":
        # Windows Terminal and recent cmd.exe support colours
        return os.environ.get("TERM_PROGRAM") is not None or "WT_SESSION" in os.environ
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


_COLOUR = _supports_colour()


def _c(code: str, text: str) -> str:
    """Wrap text in an ANSI code if supported, otherwise return plain text."""
    if _COLOUR:
        return f"{code}{text}{ColourCode.RESET}"
    return text


# ---------------------------------------------------------------------------
# Formatting constants
# ---------------------------------------------------------------------------

PRIORITY_COLOUR = {
    "high":   ColourCode.RED,
    "medium": ColourCode.YELLOW,
    "low":    ColourCode.GREEN,
}

PRIORITY_LABEL = {
    "high":   "HIGH  ",
    "medium": "MED   ",
    "low":    "LOW   ",
}


# ---------------------------------------------------------------------------
# Public rendering functions
# ---------------------------------------------------------------------------

def print_header(title: str) -> None:
    """Print a styled section header."""
    width = 60
    bar = "─" * width
    print()
    print(_c(ColourCode.CYAN, f"┌{bar}┐"))
    print(_c(ColourCode.CYAN, f"│  {title:<{width - 2}}│"))
    print(_c(ColourCode.CYAN, f"└{bar}┘"))


def print_task_list(tasks: List[Task], show_notes: bool = False) -> None:
    """
    Render a list of tasks as a formatted table.

    Columns: ID | Status | Priority | Title | Due Date
    """
    if not tasks:
        print(_c(ColourCode.GREY, "  (no tasks to display)"))
        return

    # Column widths
    col_id    = 4
    col_st    = 3
    col_pri   = 7
    col_title = 36
    col_due   = 12

    header = (
        f"{'ID':<{col_id}}  "
        f"{'St':<{col_st}}  "
        f"{'Pri':<{col_pri}}  "
        f"{'Title':<{col_title}}  "
        f"{'Due Date':<{col_due}}"
    )
    separator = "─" * len(header)

    print(_c(ColourCode.BOLD + ColourCode.WHITE, f"  {header}"))
    print(_c(ColourCode.GREY, f"  {separator}"))

    for task in tasks:
        # Status indicator
        if task.completed:
            status = _c(ColourCode.GREEN, "✓")
        elif task.is_overdue():
            status = _c(ColourCode.RED, "!")
        else:
            status = _c(ColourCode.GREY, "○")

        # Priority badge
        pri_label = PRIORITY_LABEL[task.priority]
        pri_coloured = _c(PRIORITY_COLOUR[task.priority], pri_label)

        # Title (truncate if needed, grey out completed tasks)
        title = task.title if len(task.title) <= col_title else task.title[: col_title - 1] + "…"
        if task.completed:
            title = _c(ColourCode.GREY, title)

        # Due date (red if overdue)
        due = task.due_date or "—"
        if task.is_overdue():
            due = _c(ColourCode.RED, due)

        row = (
            f"{task.task_id:<{col_id}}  "
            f"{status:<{col_st}}  "
            f"{pri_coloured:<{col_pri}}  "
            f"{title:<{col_title}}  "
            f"{due:<{col_due}}"
        )
        print(f"  {row}")

        # Optionally show notes below the main row
        if show_notes and task.notes:
            for line in task.notes.splitlines():
                print(_c(ColourCode.DIM, f"       ↳ {line}"))

    print()


def print_task_detail(task: Task) -> None:
    """Print a full-detail view of a single task."""
    width = 56
    bar = "─" * width

    status = "Completed ✓" if task.completed else ("Overdue !" if task.is_overdue() else "Pending ○")
    pri_colour = PRIORITY_COLOUR[task.priority]

    print()
    print(_c(ColourCode.CYAN, f"  ┌{bar}┐"))
    print(_c(ColourCode.CYAN, f"  │  ") + _c(ColourCode.BOLD, f"Task #{task.task_id:<{width - 8}}") + _c(ColourCode.CYAN, "  │"))
    print(_c(ColourCode.CYAN, f"  ├{bar}┤"))

    def row(label: str, value: str, colour: str = ColourCode.WHITE) -> None:
        pad = width - len(label) - len(value) - 4
        line = f"  {label}: {_c(colour, value)}{' ' * max(pad, 0)}"
        print(_c(ColourCode.CYAN, "  │") + line + _c(ColourCode.CYAN, "│"))

    row("  Title   ", task.title)
    row("  Status  ", status)
    row("  Priority", task.priority.capitalize(), pri_colour)
    row("  Due Date", task.due_date or "—")
    row("  Created ", task.created_at)
    if task.completed_at:
        row("  Finished", task.completed_at, ColourCode.GREEN)
    if task.notes:
        print(_c(ColourCode.CYAN, f"  ├{bar}┤"))
        for line in task.notes.splitlines():
            row("  Notes   ", line[:width - 14])

    print(_c(ColourCode.CYAN, f"  └{bar}┘"))
    print()


def print_stats(stats: dict) -> None:
    """Print a summary statistics panel."""
    print()
    print(_c(ColourCode.BOLD, "  📊 Summary"))
    print(_c(ColourCode.GREY, "  " + "─" * 30))
    print(f"  Total tasks  : {_c(ColourCode.CYAN, str(stats['total']))}")
    print(f"  Pending      : {_c(ColourCode.YELLOW, str(stats['pending']))}")
    print(f"  Completed    : {_c(ColourCode.GREEN, str(stats['completed']))}")
    print(f"  Overdue      : {_c(ColourCode.RED, str(stats['overdue']))}")
    print()


def print_success(msg: str) -> None:
    print(_c(ColourCode.GREEN, f"  ✓ {msg}"))


def print_error(msg: str) -> None:
    print(_c(ColourCode.RED, f"  ✗ {msg}"))


def print_info(msg: str) -> None:
    print(_c(ColourCode.CYAN, f"  ℹ {msg}"))


def print_warning(msg: str) -> None:
    print(_c(ColourCode.YELLOW, f"  ⚠ {msg}"))


def print_help() -> None:
    """Print the full command reference."""
    print_header("To-Do Manager — Command Reference")
    commands = [
        ("add",              "add",                      "Add a new task (interactive prompts)"),
        ("list   [options]", "list -s pending -p high",  "List tasks (filters/sorting below)"),
        ("view   <id>",      "view 3",                   "Show full details of one task"),
        ("done   <id>",      "done 2",                   "Mark a task as completed"),
        ("undo   <id>",      "undo 2",                   "Reopen a completed task"),
        ("edit   <id>",      "edit 5",                   "Edit a task (interactive prompts)"),
        ("remove <id>",      "remove 4",                 "Delete a task permanently"),
        ("search <query>",   "search meeting",           "Search tasks by title or notes"),
        ("clear",            "clear",                    "Remove all completed tasks"),
        ("stats",            "stats",                    "Show summary statistics"),
        ("help",             "help",                     "Show this help screen"),
        ("quit / exit",      "quit",                     "Exit the application"),
    ]

    print(_c(ColourCode.BOLD, "  Command             Example                     Description"))
    print(_c(ColourCode.GREY, "  " + "─" * 72))
    for cmd, example, desc in commands:
        print(
            f"  {_c(ColourCode.CYAN, f'{cmd:<20}')}"
            f"{_c(ColourCode.GREY, f'{example:<28}')}"
            f"{desc}"
        )

    print()
    print(_c(ColourCode.BOLD, "  list options:"))
    list_opts = [
        ("-s, --status",   "all | pending | completed   (default: all)"),
        ("-p, --priority", "all | low | medium | high   (default: all)"),
        ("-o, --sort",     "id  | priority | due_date | title  (default: id)"),
        ("-n, --notes",    "Also show notes below each task"),
    ]
    for opt, desc in list_opts:
        print(f"  {_c(ColourCode.YELLOW, f'{opt:<18}')}  {desc}")
    print()
