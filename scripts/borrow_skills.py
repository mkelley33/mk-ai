"""Borrow third-party skills: clone their skill sources and link them in.

Borrowing reads the skill sources listed in ``scripts/third-party-skills.json``,
clones each one this machine does not have yet, puts each checkout at the commit
its entry pins, and makes its skills appear in this checkout's skills folder as
symbolic links that git ignores. Nothing is copied. A checkout that is already
at its pinned commit is left exactly as it is, and none is ever pulled.

Run it from the primary checkout, never from a linked worktree:

    uv run python scripts/borrow_skills.py [--dry-run] [--home PATH]

Borrowing never replaces anything: if anything already occupies a checkout's
folder or a link's path it reports every conflict on the error stream, clones
and switches nothing, creates no link, and exits with status 1.
"""

import argparse
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from borrowing_run import borrow_skills, stopped_result
from checkout import DEFAULT_CHECKOUT, worktree_refusal
from checkout_readying import Surroundings
from result import Result, print_result
from skill_sources import MANIFEST, ManifestError, parse_manifest
from subprocess_git import SubprocessGit


def run(
    checkout: Path,
    home: Path,
    manifest: Path,
    surroundings: Surroundings,
    *,
    dry_run: bool = False,
) -> Result:
    """Borrow the skills of every skill source listed in a manifest file.

    Args:
        checkout: The root folder of the checkout the script belongs to.
        home: The person's home folder.
        manifest: The file listing the skill sources.
        surroundings: The git, the clock, and what receives each step of
            cloning as soon as it is known.
        dry_run: Report what would change without changing anything.

    Returns:
        The exit code and the lines to report, as ``borrow_skills`` describes.
        Running from a linked worktree is refused, because the links would be
        created where no agent home looks and would vanish with the worktree.
        A manifest that cannot be read or used is refused too. Like every run
        that is stopped, these end with how long the run took.
    """
    started = surroundings.clock()
    wrong_checkout = worktree_refusal(checkout)
    if wrong_checkout:
        return stopped_result(wrong_checkout, surroundings, started)
    try:
        text = manifest.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        unreadable = (
            f"Cannot read the skill sources in {manifest}: it is not UTF-8 text"
        )
        return stopped_result((unreadable,), surroundings, started)
    except OSError as error:
        unreadable = f"Cannot read the skill sources in {manifest}: {error}"
        return stopped_result((unreadable,), surroundings, started)
    try:
        sources = parse_manifest(text, home)
    except ManifestError as error:
        unusable = f"Cannot use the skill sources in {manifest}: {error}"
        return stopped_result((unusable,), surroundings, started)
    return borrow_skills(checkout, sources, surroundings, dry_run=dry_run)


def _print_now(line: str) -> None:
    """Print a line at once, so it stays in order with git's progress meter."""
    print(line, flush=True)


def _parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the command-line options."""
    parser = argparse.ArgumentParser(
        description="Clone third-party skill sources and link their skills in."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show what would change without changing anything",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=None,
        metavar="PATH",
        help="use PATH as the home folder (default: your own home folder)",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None, *, checkout: Path = DEFAULT_CHECKOUT
) -> int:
    """Run the script from the command line.

    Args:
        argv: The command-line arguments, or ``None`` to read ``sys.argv``.
        checkout: The checkout to borrow into, whose manifest is read; the
            one holding this script.

    Returns:
        The process exit code: 0 on success, 1 when the run was refused.
    """
    arguments = _parse_arguments(argv)
    home = Path.home() if arguments.home is None else arguments.home
    return print_result(
        run(
            checkout,
            home.expanduser().absolute(),
            checkout / MANIFEST,
            Surroundings(git=SubprocessGit(), clock=time.monotonic, report=_print_now),
            dry_run=arguments.dry_run,
        )
    )


if __name__ == "__main__":
    sys.exit(main())
