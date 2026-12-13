"""One run of borrowing: decide, clone what is missing, decide again, carry out.

A run is decided before anything is cloned and again after cloning, so that
whatever is in the way stops it as early as it can be seen. However a run ends,
it ends as a result: the lines to report and an exit code.
"""

from collections.abc import Sequence
from pathlib import Path

from borrowing_plan import Borrowing, cannot_be_ignored, plan_borrowing
from git_checkouts import CloneError, GitError
from ignore_file import IGNORE_FILE, IgnoreFileError
from links import LinkError
from result import EXIT_OK, EXIT_REFUSED, Result
from skill_offers import UnsearchableError
from skill_sources import SkillSource
from source_checkouts import Surroundings, clone_missing, elapsed, inspect_checkouts

LINK_AGENT_FILES_COMMAND = "uv run python scripts/link_agent_files.py"
CLONES_ARE_KEPT = (
    "Nothing was linked. Checkouts already cloned are kept, so fix the problem "
    "and run it again."
)
DONE_SO_FAR_IS_KEPT = (
    f"What was already cloned, added to {IGNORE_FILE}, and linked is kept, so "
    "fix the problem and run it again."
)


def _could_not_ask_git(error: GitError) -> str:
    """Word the refusal of a run that git gave no answer to."""
    return f"Nothing was linked, because git could not answer: {error}"


class _InTheWayError(RuntimeError):
    """A run found something in its way before it linked or ignored anything.

    Attributes:
        lines: The lines that say what, as the plan worded them.
    """

    def __init__(self, lines: tuple[str, ...]) -> None:
        """Keep the lines that say what is in the way."""
        super().__init__("\n".join(lines))
        self.lines = lines


def _count(number: int, noun: str) -> str:
    """Format a count with its noun, plural unless there is exactly one."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _ending(
    borrowing: Borrowing, source_count: int, took: str, *, dry_run: bool
) -> tuple[str, ...]:
    """Word the last lines of a run that went through: its summary."""
    if dry_run:
        return (f"Dry run finished in {took}: nothing was changed.",)
    return (
        f"Borrowed {_count(len(borrowing.link_plan.links), 'skill')} from "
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


def _carry_through(
    checkout: Path,
    sources: Sequence[SkillSource],
    surroundings: Surroundings,
    *,
    dry_run: bool,
) -> Borrowing:
    """Decide a run, clone what is missing, decide again, and carry it out.

    Returns:
        What the run did, or what a dry run would do.

    Raises:
        _InTheWayError: If something is in the way. Nothing was cloned when
            it could be seen before cloning, and nothing was linked or
            ignored either way.
        CloneError: If a clone failed. Nothing was linked or ignored.
        IgnoreFileError: If the links cannot be kept out of git. No link was
            created.
        GitError: If git gave no answer. No link was created.
        UnsearchableError: If a skill source's checkout cannot be searched.
        LinkError: If a link cannot be created. The ignore file may then
            hold patterns for links that do not exist yet, which is harmless.
    """
    checkouts = inspect_checkouts(sources, surroundings.git)

    def plan(readable: Sequence[SkillSource]) -> Borrowing:
        """Decide what the run would do, reading only ``readable`` checkouts."""
        without_checkout = tuple(source for source in sources if source not in readable)
        return plan_borrowing(checkout, readable, without_checkout)

    borrowing = plan(checkouts.cloned)
    in_the_way = (*checkouts.refusal, *borrowing.refusal)
    if in_the_way:
        raise _InTheWayError(in_the_way)
    cloned = clone_missing(checkouts.unblocked, surroundings, dry_run=dry_run)
    if cloned != checkouts.cloned:
        borrowing = plan(cloned)
        if borrowing.refusal:
            raise _InTheWayError(borrowing.refusal)
    if not dry_run:
        borrowing.carry_out(surroundings.git)
    return borrowing


def borrow_skills(
    checkout: Path,
    sources: Sequence[SkillSource],
    surroundings: Surroundings,
    *,
    dry_run: bool,
) -> Result:
    """Clone each missing skill source, then link every skill into ``checkout``.

    Everything the run would do is decided before any of it is done, twice:
    once before anything is cloned, with the skill sources' checkouts that
    exist, and again after cloning if that added one. Whatever can be seen to
    be in the way before cloning therefore stops the run with nothing cloned,
    and all of it is listed together: a blocked checkout, a conflict, a
    missing skill, an ignore file that cannot be used. What only a new
    checkout reveals stops the run with nothing linked or ignored. A dry run
    reports the decision and stops. A real run writes the ignore file and asks
    git whether it ignores every link before it creates one, so no link is
    ever left for git to pick up.

    Args:
        checkout: The root folder of the primary checkout.
        sources: The skill sources to borrow from.
        surroundings: The git, the clock, and what receives each step of
            cloning as soon as it is known.
        dry_run: Report what would change without changing anything.

    Returns:
        Exit code 0 with one line per link, exception, and ignore pattern and
        a summary, when every skill is linked and ignored. Exit code 1 with
        the lines that say why and how long the run took, when it was stopped:
        by a conflict, a missing skill, a failed clone, a link that cannot be
        kept out of git, git giving no answer, a skill source's checkout that
        could not be searched, or a link that could not be created. A run
        stopped after it wrote the ignore file leaves the patterns there, for
        links that may not exist yet, which is harmless; running it again
        finishes the job. An error of ``report`` itself is not caught.
    """
    started = surroundings.clock()
    try:
        borrowing = _carry_through(checkout, sources, surroundings, dry_run=dry_run)
    except _InTheWayError as error:
        stopped = error.lines
    except CloneError as error:
        stopped = (str(error), CLONES_ARE_KEPT)
    except IgnoreFileError as error:
        stopped = (cannot_be_ignored(error),)
    except GitError as error:
        stopped = (_could_not_ask_git(error),)
    except (UnsearchableError, LinkError) as error:
        stopped = (f"Stopped: {error}", DONE_SO_FAR_IS_KEPT)
    else:
        took = elapsed(surroundings.clock() - started)
        ending = _ending(borrowing, len(sources), took, dry_run=dry_run)
        return Result(EXIT_OK, (*borrowing.lines(dry_run=dry_run), *ending))
    return stopped_result(stopped, surroundings, started)
