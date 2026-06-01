"""
cli.py - Command-line dispatcher

Design choice: Each command is handled by its own method (_cmd_*). The
dispatch table maps command names to methods, making it trivial to add
new commands without touching the parsing loop. Argument parsing is done
with argparse for the 'list' command (which has options) and with simple
positional parsing for the remaining short commands.
"""

import argparse
import shlex
import sys

from manager import TaskManager, TaskNotFoundError
from storage import StorageError
import display as ui
import validators as v


class CLI:
    """
    Interactive REPL (Read-Eval-Print Loop) for the To-Do Manager.

    The user types commands at a prompt; each command is parsed and
    dispatched to the corresponding handler method.
    """

    PROMPT = "\n  > "

    def __init__(self, manager: TaskManager):
        self._mgr = manager
        self._running = False

        # Dispatch table: command name → handler
        self._dispatch = {
            "add":    self._cmd_add,
            "list":   self._cmd_list,
            "ls":     self._cmd_list,       # alias
            "view":   self._cmd_view,
            "done":   self._cmd_done,
            "complete": self._cmd_done,     # alias
            "undo":   self._cmd_undo,
            "edit":   self._cmd_edit,
            "remove": self._cmd_remove,
            "rm":     self._cmd_remove,     # alias
            "delete": self._cmd_remove,     # alias
            "search": self._cmd_search,
            "find":   self._cmd_search,     # alias
            "clear":  self._cmd_clear,
            "stats":  self._cmd_stats,
            "help":   self._cmd_help,
            "quit":   self._cmd_quit,
            "exit":   self._cmd_quit,       # alias
            "q":      self._cmd_quit,       # alias
        }

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Start the interactive REPL."""
        self._print_welcome()
        self._running = True

        while self._running:
            try:
                raw = input(self.PROMPT)
            except (EOFError, KeyboardInterrupt):
                # Ctrl-D / Ctrl-C exits cleanly
                print()
                self._cmd_quit([])
                break

            raw = raw.strip()
            if not raw:
                continue  # Empty line — just re-prompt

            self._dispatch_line(raw)

    def _dispatch_line(self, line: str) -> None:
        """
        Parse a raw input line into a command name + argument list,
        then call the appropriate handler.
        """
        try:
            # shlex.split handles quoted strings (e.g. search "buy milk")
            parts = shlex.split(line)
        except ValueError as exc:
            ui.print_error(f"Parse error: {exc}")
            return

        if not parts:
            return

        cmd = parts[0].lower()
        args = parts[1:]

        handler = self._dispatch.get(cmd)
        if handler is None:
            ui.print_error(
                f"Unknown command: '{cmd}'. Type 'help' for a list of commands."
            )
            return

        try:
            handler(args)
        except TaskNotFoundError as exc:
            ui.print_error(str(exc))
        except ValueError as exc:
            ui.print_error(str(exc))
        except StorageError as exc:
            ui.print_error(f"Storage error: {exc}")
        except KeyboardInterrupt:
            print()  # Ctrl-C during a sub-prompt just cancels the command

    # ------------------------------------------------------------------
    # Command handlers
    # ------------------------------------------------------------------

    def _cmd_add(self, args: list) -> None:
        """add — interactively create a new task."""
        fields = v.prompt_new_task()
        task = self._mgr.add_task(**fields)
        ui.print_success(f"Task #{task.task_id} '{task.title}' added.")

    def _cmd_list(self, args: list) -> None:
        """list [-s status] [-p priority] [-o sort] [-n]"""
        parser = _make_list_parser()
        try:
            opts = parser.parse_args(args)
        except SystemExit:
            # argparse calls sys.exit() on bad arguments; we intercept that.
            return

        tasks = self._mgr.get_all(
            filter_status=opts.status,
            filter_priority=opts.priority,
            sort_by=opts.sort,
        )

        label = "All Tasks"
        if opts.status != "all":
            label = opts.status.capitalize() + " Tasks"
        if opts.priority != "all":
            label += f" [{opts.priority} priority]"

        ui.print_header(label)
        ui.print_task_list(tasks, show_notes=opts.notes)
        ui.print_info(f"{len(tasks)} task(s) shown.")

    def _cmd_view(self, args: list) -> None:
        """view <id>"""
        task_id = _require_id(args, "view")
        if task_id is None:
            return
        task = self._mgr.get_task(task_id)
        ui.print_task_detail(task)

    def _cmd_done(self, args: list) -> None:
        """done <id>"""
        task_id = _require_id(args, "done")
        if task_id is None:
            return
        task = self._mgr.complete_task(task_id)
        ui.print_success(f"Task #{task.task_id} '{task.title}' marked as completed.")

    def _cmd_undo(self, args: list) -> None:
        """undo <id>"""
        task_id = _require_id(args, "undo")
        if task_id is None:
            return
        task = self._mgr.uncomplete_task(task_id)
        ui.print_success(f"Task #{task.task_id} '{task.title}' reopened.")

    def _cmd_edit(self, args: list) -> None:
        """edit <id>"""
        task_id = _require_id(args, "edit")
        if task_id is None:
            return
        task = self._mgr.get_task(task_id)
        updates = v.prompt_edit_task(task)
        if not updates:
            ui.print_info("No changes made.")
            return
        self._mgr.edit_task(task.task_id, **updates)
        ui.print_success(f"Task #{task.task_id} updated.")

    def _cmd_remove(self, args: list) -> None:
        """remove <id>"""
        task_id = _require_id(args, "remove")
        if task_id is None:
            return
        task = self._mgr.get_task(task_id)
        ui.print_warning(f"You are about to permanently delete: '{task.title}'")
        if not v.confirm("Are you sure?"):
            ui.print_info("Deletion cancelled.")
            return
        self._mgr.remove_task(task_id)
        ui.print_success(f"Task #{task_id} deleted.")

    def _cmd_search(self, args: list) -> None:
        """search <query>"""
        if not args:
            ui.print_error("Usage: search <query>")
            return
        query = " ".join(args)
        results = self._mgr.search(query)
        ui.print_header(f"Search results for '{query}'")
        ui.print_task_list(results)
        ui.print_info(f"{len(results)} task(s) found.")

    def _cmd_clear(self, args: list) -> None:
        """clear — remove all completed tasks."""
        count = self._mgr.stats()["completed"]
        if count == 0:
            ui.print_info("No completed tasks to clear.")
            return
        ui.print_warning(f"This will permanently remove {count} completed task(s).")
        if not v.confirm("Proceed?"):
            ui.print_info("Cancelled.")
            return
        removed = self._mgr.clear_completed()
        ui.print_success(f"Removed {removed} completed task(s).")

    def _cmd_stats(self, args: list) -> None:
        """stats — show summary statistics."""
        ui.print_stats(self._mgr.stats())

    def _cmd_help(self, args: list) -> None:
        """help — show command reference."""
        ui.print_help()

    def _cmd_quit(self, args: list) -> None:
        """quit — exit the application."""
        self._running = False
        print("\n  Goodbye! 👋\n")

    # ------------------------------------------------------------------
    # Welcome banner
    # ------------------------------------------------------------------

    def _print_welcome(self) -> None:
        banner = r"""
  ╔══════════════════════════════════════════════╗
  ║   ✅  To-Do List Manager  v1.0               ║
  ║   Type 'help' for commands, 'quit' to exit   ║
  ╚══════════════════════════════════════════════╝"""
        print(ui._c(ui.ColourCode.CYAN, banner))
        # Auto-show the task list on startup if there are tasks
        stats = self._mgr.stats()
        if stats["total"] > 0:
            self._cmd_list([])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _require_id(args: list, command: str):
    """
    Parse the first argument as a positive integer task ID.
    Prints an error and returns None if the argument is missing or invalid.
    """
    if not args:
        ui.print_error(f"Usage: {command} <id>   (e.g. '{command} 3')")
        return None
    try:
        task_id = int(args[0])
        if task_id <= 0:
            raise ValueError
        return task_id
    except ValueError:
        ui.print_error(f"'{args[0]}' is not a valid task ID. Please use a positive integer.")
        return None


def _make_list_parser() -> argparse.ArgumentParser:
    """
    Build an ArgumentParser for the 'list' command.

    We suppress the default exit-on-error behaviour by subclassing.
    """

    class _NoExitParser(argparse.ArgumentParser):
        def error(self, message: str) -> None:
            ui.print_error(f"list: {message}")
            self.print_usage(sys.stderr)
            raise SystemExit(2)

    parser = _NoExitParser(prog="list", add_help=False)
    parser.add_argument("-s", "--status",   default="all",
                        choices=["all", "pending", "completed"])
    parser.add_argument("-p", "--priority", default="all",
                        choices=["all", "low", "medium", "high"])
    parser.add_argument("-o", "--sort",     default="id",
                        choices=["id", "priority", "due_date", "title"])
    parser.add_argument("-n", "--notes",    action="store_true",
                        help="Show task notes")
    return parser
