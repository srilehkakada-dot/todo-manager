"""
validators.py - User-input validation and prompting helpers

Design choice: Keeping prompting logic separate from both the CLI dispatcher
and the business layer means validation rules are defined once and reused for
both 'add' and 'edit' commands. All prompt functions return validated,
clean Python values (never raw strings that may be empty or malformed).
"""

import re
from datetime import datetime
from typing import Optional

from display import print_error, _c, ColourCode


# ---------------------------------------------------------------------------
# Low-level input helpers
# ---------------------------------------------------------------------------

def prompt(label: str, default: str = "", required: bool = False) -> str:
    """
    Show a prompt and return stripped input.

    If the field is required and the user submits nothing, we keep asking.
    If a default is provided it is shown in brackets.
    """
    hint = f" [{default}]" if default else (" (required)" if required else "")
    while True:
        raw = input(f"  {label}{hint}: ").strip()
        if raw:
            return raw
        if not required:
            return default
        print_error("This field is required. Please enter a value.")


def prompt_choice(label: str, choices: tuple, default: str = "") -> str:
    """
    Prompt until the user enters one of the valid choices (case-insensitive).
    """
    choices_str = "/".join(choices)
    hint = f" [{default}]" if default else ""
    while True:
        raw = input(f"  {label} ({choices_str}){hint}: ").strip().lower()
        if not raw and default:
            return default
        if raw in choices:
            return raw
        print_error(f"Please choose from: {choices_str}")


def prompt_optional_date(label: str, default: str = "") -> Optional[str]:
    """
    Prompt for an optional YYYY-MM-DD date.
    Returns None if the user leaves it blank (or enters 'none'/'clear').
    """
    hint = f" [{default or 'YYYY-MM-DD or leave blank'}]"
    while True:
        raw = input(f"  {label}{hint}: ").strip()
        if not raw:
            # Keep existing value (or None for new tasks)
            return default if default else None
        if raw.lower() in ("none", "clear", "-"):
            return None  # Explicitly clearing the due date
        try:
            datetime.strptime(raw, "%Y-%m-%d")
            return raw
        except ValueError:
            print_error("Invalid date format. Use YYYY-MM-DD (e.g. 2025-12-31) or leave blank.")


def prompt_int(label: str) -> Optional[int]:
    """
    Prompt for an integer task ID.
    Returns None if the user enters nothing (cancel gesture).
    """
    raw = input(f"  {label}: ").strip()
    if not raw:
        return None
    try:
        value = int(raw)
        if value <= 0:
            raise ValueError
        return value
    except ValueError:
        print_error(f"'{raw}' is not a valid positive integer.")
        return None


# ---------------------------------------------------------------------------
# Composite prompts for add / edit workflows
# ---------------------------------------------------------------------------

def prompt_new_task() -> dict:
    """
    Interactively collect all fields for a new task.
    Returns a dict suitable for TaskManager.add_task(**result).
    """
    print(_c(ColourCode.BOLD, "\n  ── New Task ──────────────────────────────────"))
    title    = prompt("Title", required=True)
    notes    = prompt("Notes (optional)")
    priority = prompt_choice("Priority", Task.VALID_PRIORITIES, default="medium")
    due_date = prompt_optional_date("Due date")
    return dict(title=title, notes=notes, priority=priority, due_date=due_date)


def prompt_edit_task(task) -> dict:
    """
    Interactively collect updated fields for an existing task.
    Each field shows the current value as the default; pressing Enter keeps it.
    Returns a dict of only the fields that should be updated.
    """
    print(_c(ColourCode.BOLD, f"\n  ── Edit Task #{task.task_id} ─────────────────────────"))
    print(_c(ColourCode.GREY, "  (Press Enter to keep the current value)\n"))

    updates: dict = {}

    new_title = prompt("Title", default=task.title)
    if new_title != task.title:
        updates["title"] = new_title

    new_notes = prompt("Notes", default=task.notes)
    if new_notes != task.notes:
        updates["notes"] = new_notes

    new_priority = prompt_choice("Priority", Task.VALID_PRIORITIES, default=task.priority)
    if new_priority != task.priority:
        updates["priority"] = new_priority

    new_due = prompt_optional_date("Due date", default=task.due_date or "")
    # None means the user explicitly cleared it; "" would mean no change handled above
    if new_due != task.due_date:
        updates["due_date"] = new_due if new_due is not None else ""

    return updates


def confirm(question: str) -> bool:
    """Ask a yes/no question. Returns True only for 'y' / 'yes'."""
    answer = input(f"  {question} (y/N): ").strip().lower()
    return answer in ("y", "yes")


# Avoid circular imports: import Task here (after defining functions that use it)
from task import Task  # noqa: E402
