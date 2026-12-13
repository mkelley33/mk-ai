"""The one entry point of this repository's commands: ``link`` and ``borrow``.

``link`` makes this repository's agent files appear in a person's agent homes,
and ``borrow`` makes third-party skills appear among this repository's skills.
Each command is a package beside this file. Only this file reads the command
line; it hands a command the real git, clock, and screen the command needs,
and prints the result the command returns.

Run it from the primary checkout, never from a linked worktree:

    uv run python scripts/mk_ai.py link [--dry-run] [--unlink] [--home PATH]
    uv run python scripts/mk_ai.py borrow [--dry-run] [--home PATH]
"""

import argparse
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from borrowing import borrow_skills
from borrowing.checkout_readying import Surroundings
from borrowing.skill_sources import MANIFEST
from borrowing.subprocess_git import SubprocessGit
from linking import link_agent_files
from shared.checkout import DEFAULT_CHECKOUT
from shared.result import Result, print_result


def _link(arguments: argparse.Namespace, checkout: Path, home: Path) -> Result:
    """Run ``link``: link the agent files of ``checkout``, or unlink them."""
    return link_agent_files.run(
        checkout, home, unlink=arguments.unlink, dry_run=arguments.dry_run
    )


def _print_now(line: str) -> None:
    """Print a line at once, so it stays in order with git's progress meter."""
    print(line, flush=True)


def _borrow(arguments: argparse.Namespace, checkout: Path, home: Path) -> Result:
    """Run ``borrow`` with the real git, the real clock, and the screen."""
    surroundings = Surroundings(
        git=SubprocessGit(), clock=time.monotonic, report=_print_now
    )
    return borrow_skills.run(
        checkout, home, checkout / MANIFEST, surroundings, dry_run=arguments.dry_run
    )


def _parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the command line: one command, followed by its options."""
    every_command = argparse.ArgumentParser(add_help=False)
    every_command.add_argument(
        "--dry-run",
        action="store_true",
        help="show what would change without changing anything",
    )
    every_command.add_argument(
        "--home",
        type=Path,
        default=None,
        metavar="PATH",
        help="use PATH as the home folder (default: your own home folder)",
    )

    parser = argparse.ArgumentParser(
        description="Link this repository's agent files into your agent homes, "
        "or borrow third-party skills into this repository."
    )
    commands = parser.add_subparsers(title="commands", dest="command", required=True)

    link = commands.add_parser(
        "link",
        parents=[every_command],
        help="link this repository's agent files into your agent homes",
        description="Link this repository's agent files into your agent homes.",
    )
    link.add_argument(
        "--unlink",
        action="store_true",
        help="remove the links, and dangling Claude skill links of the same form",
    )
    link.set_defaults(run=_link)

    borrow = commands.add_parser(
        "borrow",
        parents=[every_command],
        help="clone third-party skill sources and link their skills in",
        description="Clone third-party skill sources and link their skills in.",
    )
    borrow.set_defaults(run=_borrow)
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None, *, checkout: Path = DEFAULT_CHECKOUT
) -> int:
    """Run one command from the command line.

    Args:
        argv: The command-line arguments, or ``None`` to read ``sys.argv``.
        checkout: The checkout the command works on; the one holding this
            script.

    Returns:
        The process exit code: 0 on success, 1 when the run was refused.

    Raises:
        SystemExit: With status 2 when no command is named, or the command
            line cannot be understood. Nothing has been run then.
    """
    arguments = _parse_arguments(argv)
    home = Path.home() if arguments.home is None else arguments.home
    return print_result(
        arguments.run(arguments, checkout, home.expanduser().absolute())
    )


if __name__ == "__main__":
    sys.exit(main())
