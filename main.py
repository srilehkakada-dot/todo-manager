#!/usr/bin/env python3
"""
main.py - Application entry point

Usage:
    python main.py                     # default data file (~/.todo_manager/tasks.json)
    python main.py --data /tmp/tasks.json   # custom data file path

Design choice: main.py is intentionally thin — it only wires together the
three top-level objects (storage, manager, CLI) and starts the REPL.
No business logic lives here.
"""

import argparse
import sys

from storage import JSONStorage, StorageError
from manager import TaskManager
from cli import CLI
import display as ui


def parse_args():
    parser = argparse.ArgumentParser(
        description="To-Do List Manager — a simple CLI task tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --data ./my_tasks.json
        """,
    )
    parser.add_argument(
        "--data",
        metavar="PATH",
        default=None,
        help=(
            "Path to the JSON data file "
            f"(default: ~/.todo_manager/tasks.json)"
        ),
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Initialise storage (custom path or default)
    storage_kwargs = {"filepath": args.data} if args.data else {}
    try:
        storage = JSONStorage(**storage_kwargs)
        manager = TaskManager(storage=storage)
    except StorageError as exc:
        ui.print_error(f"Failed to initialise storage: {exc}")
        sys.exit(1)

    # Start the interactive CLI
    app = CLI(manager)
    app.run()


if __name__ == "__main__":
    main()
