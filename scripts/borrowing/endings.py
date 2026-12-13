"""How a run of borrowing ends, in words: what it did, or why it stopped.

However a run ends, it ends as a result: the lines to report and an exit code.
These are the lines that close one: the summary of a run that went through,
and what is kept of a run that was stopped, with how long it took.
"""

from borrowing.checkout_readying import Surroundings, elapsed
from borrowing.git_checkouts import GitError
from borrowing.ignore_file import IGNORE_FILE
from shared.result import EXIT_REFUSED, Result

LINK_AGENT_FILES_COMMAND = "uv run python scripts/mk_ai.py link"
CLONES_ARE_KEPT = (
    "Nothing was linked. Checkouts already cloned are kept, so fix the problem "
    "and run it again."
)
SWITCHES_ARE_KEPT = (
    "Nothing was linked. Checkouts already cloned or switched are kept, so fix "
    "the problem and run it again."
)
DONE_SO_FAR_IS_KEPT = (
    f"What was already cloned, added to {IGNORE_FILE}, and linked is kept, so "
    "fix the problem and run it again."
)


def could_not_ask_git(error: GitError) -> str:
    """Word the refusal of a run that git gave no answer to."""
    return f"Nothing was linked, because git could not answer: {error}"


def _count(number: int, noun: str) -> str:
    """Format a count with its noun, plural unless there is exactly one."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def ending(
    skill_count: int, source_count: int, took: str, *, dry_run: bool
) -> tuple[str, ...]:
    """Word the last lines of a run that went through: its summary.

    Args:
        skill_count: How many skills the run linked, or found linked.
        source_count: How many skill sources it borrowed from.
        took: How long the run took, as a report line gives it.
        dry_run: Whether the run only reported what it would do.

    Returns:
        For a dry run, the one line that says nothing was changed. For a
        real run, the counts and the command for the next step.
    """
    if dry_run:
        return (f"Dry run finished in {took}: nothing was changed.",)
    return (
        f"Borrowed {_count(skill_count, 'skill')} from "
        f"{_count(source_count, 'skill source')} in {took}.",
        f"Run `{LINK_AGENT_FILES_COMMAND}` to link them into your agent homes.",
    )


def stopped_result(
    lines: tuple[str, ...], surroundings: Surroundings, started: float
) -> Result:
    """End a run that was stopped: the lines that say why, then how long it took.

    Args:
        lines: The lines that say why the run was stopped.
        surroundings: The clock that says how long the run took.
        started: The time the run started, as that clock gave it.

    Returns:
        Exit code 1 with ``lines`` and a last line giving the elapsed time.
    """
    took = elapsed(surroundings.clock() - started)
    return Result(EXIT_REFUSED, (*lines, f"Stopped after {took}."))
