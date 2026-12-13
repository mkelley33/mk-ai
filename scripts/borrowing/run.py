"""One run of borrowing: decide, ready the checkouts, decide again, carry out.

A run is decided before any checkout is cloned or switched to its pinned commit,
and again afterwards, so that whatever is in the way stops it as early as it
can be seen. However a run ends, it ends as a result: the lines to report and
an exit code, which ``endings`` words.
"""

from collections.abc import Sequence
from pathlib import Path

from borrowing.carrying_out import carry_out
from borrowing.checkout_readying import Surroundings, elapsed, ready_checkouts
from borrowing.endings import (
    CLONES_ARE_KEPT,
    DONE_SO_FAR_IS_KEPT,
    SWITCHES_ARE_KEPT,
    could_not_ask_git,
    ending,
    stopped_result,
)
from borrowing.git_checkouts import CloneError, GitError, SwitchError
from borrowing.ignore_file import IgnoreFileError
from borrowing.plan import Borrowing, cannot_be_ignored, plan_borrowing
from borrowing.skill_offers import UnsearchableError
from borrowing.skill_renames import RenameError
from borrowing.skill_sources import SkillSource
from borrowing.source_checkouts import inspect_checkouts
from shared.link_plans import LinkError
from shared.result import EXIT_OK, Result


class _InTheWayError(RuntimeError):
    """A run found something in its way before it linked or ignored anything.

    Attributes:
        lines: The lines that say what, as the plan worded them.
    """

    def __init__(self, lines: tuple[str, ...]) -> None:
        """Keep the lines that say what is in the way."""
        super().__init__("\n".join(lines))
        self.lines = lines


def _carry_through(
    checkout: Path,
    sources: Sequence[SkillSource],
    surroundings: Surroundings,
    *,
    dry_run: bool,
) -> Borrowing:
    """Decide a run, ready the checkouts, decide again, and carry it out.

    A checkout is read only once it is at its pinned commit, so that what is
    linked is what that commit holds.

    Returns:
        What the run did, or what a dry run would do.

    Raises:
        _InTheWayError: If something is in the way. Nothing was cloned or
            switched when it could be seen before that, and nothing was
            linked or ignored either way.
        CloneError: If a clone failed. Nothing was linked or ignored.
        SwitchError: If a checkout could not be put at its pinned commit.
            Nothing was linked or ignored.
        IgnoreFileError: If the links cannot be kept out of git. No link was
            created.
        GitError: If git gave no answer. No link was created.
        UnsearchableError: If a skill source's checkout cannot be searched.
        RenameError: If a skill cannot be renamed after all.
        LinkError: If a link cannot be created. The ignore file may then
            hold patterns for links that do not exist yet, which is harmless.
    """
    checkouts = inspect_checkouts(sources, surroundings.git)

    def plan(ready: Sequence[SkillSource]) -> Borrowing:
        """Decide what the run would do, reading only the ``ready`` checkouts."""
        to_switch = tuple(s for s in checkouts.to_switch if s not in ready)
        with_checkout = (*ready, *to_switch)
        without_checkout = tuple(s for s in sources if s not in with_checkout)
        return plan_borrowing(
            checkout, ready, without_checkout=without_checkout, to_switch=to_switch
        )

    borrowing = plan(checkouts.ready)
    in_the_way = (*checkouts.refusal, *borrowing.refusal)
    if in_the_way:
        raise _InTheWayError(in_the_way)
    ready = ready_checkouts(checkouts.unblocked, surroundings, dry_run=dry_run)
    if ready != checkouts.ready:
        borrowing = plan(ready)
        if borrowing.refusal:
            raise _InTheWayError(borrowing.refusal)
    if not dry_run:
        carry_out(borrowing, surroundings.git)
    return borrowing


def borrow_skills(
    checkout: Path,
    sources: Sequence[SkillSource],
    surroundings: Surroundings,
    *,
    dry_run: bool,
) -> Result:
    """Ready each skill source's checkout, then link every skill into ``checkout``.

    A checkout is ready once it is cloned and at the commit its skill source
    is pinned to. Everything the run would do is decided before any of it is
    done, twice: once before anything is cloned or switched, with the
    checkouts that are ready, and again afterwards if that readied another.
    Whatever can be seen to be in the way beforehand therefore stops the run
    with nothing cloned or switched, and all of it is listed together: a
    blocked checkout, a conflict, a missing skill, an ignore file that cannot
    be used. What only a newly readied checkout reveals stops the run with
    nothing linked or ignored. A dry run
    reports the decision and stops. A real run writes the ignore file and asks
    git whether it ignores every link before it creates one, so no link is
    ever left for git to pick up.

    Args:
        checkout: The root folder of the primary checkout.
        sources: The skill sources to borrow from.
        surroundings: The git, the clock, and what receives each step of
            cloning and switching as soon as it is known.
        dry_run: Report what would change without changing anything.

    Returns:
        Exit code 0 with one line per link, exception, and ignore pattern and
        a summary, when every skill is linked and ignored. Exit code 1 with
        the lines that say why and how long the run took, when it was stopped:
        by a conflict, a missing skill, a failed clone, a checkout that could
        not be put at its pinned commit, a link that cannot be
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
    except SwitchError as error:
        stopped = (str(error), SWITCHES_ARE_KEPT)
    except IgnoreFileError as error:
        stopped = (cannot_be_ignored(error),)
    except GitError as error:
        stopped = (could_not_ask_git(error),)
    except (UnsearchableError, RenameError, LinkError) as error:
        stopped = (f"Stopped: {error}", DONE_SO_FAR_IS_KEPT)
    else:
        took = elapsed(surroundings.clock() - started)
        skill_count = len(borrowing.link_plan.links)
        summary = ending(skill_count, len(sources), took, dry_run=dry_run)
        return Result(EXIT_OK, (*borrowing.lines(dry_run=dry_run), *summary))
    return stopped_result(stopped, surroundings, started)
