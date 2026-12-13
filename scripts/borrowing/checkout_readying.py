"""Readying the checkouts of the skill sources: cloning and switching them.

A checkout is ready to be read once it is cloned and at the commit its skill
source is pinned to. Those that are not are cloned, switched, or both, one
reported step each, through the surroundings a run is handed.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from borrowing.git_checkouts import CloneError, Git, GitError, SwitchError
from borrowing.skill_renames import renamed_skill_files
from borrowing.skill_sources import SkillSource
from borrowing.source_checkouts import UnblockedSource

type Clock = Callable[[], float]
type Report = Callable[[str], None]


@dataclass(frozen=True, kw_only=True)
class Surroundings:
    """What a run reaches outside itself through: git, the time, the screen.

    A run is handed the three together, and a test hands in stand-ins.

    Attributes:
        git: What clones a repository, names a checkout's origin and commit,
            switches it to another, puts files of it back as its commit has
            them, and says which paths git would not ignore.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each step of cloning and switching as soon as it is
            known, so that it stays in order with git's own progress meter.
    """

    git: Git
    clock: Clock
    report: Report


def elapsed(seconds: float) -> str:
    """Format a duration for a report line."""
    return f"{seconds:.1f}s"


def _clone(step: str, source: SkillSource, surroundings: Surroundings) -> str:
    """Clone a skill source, timed and reported, and say which commit it is at.

    Raises:
        CloneError: If the clone fails, naming its step and how long it took.
        GitError: If git cannot say which commit the new clone is at.
    """
    git, clock, report = surroundings.git, surroundings.clock, surroundings.report
    report(f"{step}: cloning {source.repository} into {source.checkout}")
    started = clock()
    try:
        git.clone(source.repository, source.branch, source.checkout)
    except CloneError as error:
        took = elapsed(clock() - started)
        raise CloneError(f"{step}: clone failed after {took}: {error}") from error
    report(f"{step}: cloned in {elapsed(clock() - started)}")
    return git.commit_of(source.checkout)


def _switch(step: str, source: SkillSource, surroundings: Surroundings) -> None:
    """Put a skill source's checkout at its pinned commit, and report it.

    The skill files a rename may have changed are put back as their commit
    has them first, so that the change cannot stand in the way of the switch.
    The run renames those skills again once the checkout is switched.

    Raises:
        SwitchError: If the switch fails, or a skill file cannot be put back,
            naming its step.
        UnsearchableError: If the checkout cannot be searched for the skills
            that are renamed.
    """
    target = f"{source.checkout} to {source.commit}"
    git = surroundings.git
    try:
        renamed = renamed_skill_files(source)
        if renamed:
            git.restore(source.checkout, renamed)
        git.switch_to(source.checkout, source.commit)
    except (SwitchError, GitError) as error:
        raise SwitchError(f"{step}: could not switch {target}: {error}") from error
    surroundings.report(f"{step}: switched {target}")


def ready_checkouts(
    unblocked: Sequence[UnblockedSource], surroundings: Surroundings, *, dry_run: bool
) -> tuple[SkillSource, ...]:
    """Clone every missing checkout and put each at its pinned commit.

    One numbered step per skill source is reported. A checkout that is already
    at its pinned commit is left exactly as it is, branch and all.

    Args:
        unblocked: The skill sources whose checkout is free or cloned.
        surroundings: The git that clones and switches, the clock that times
            each clone, and what receives each step.
        dry_run: Report each clone and switch that would be made without
            making it.

    Returns:
        The skill sources whose checkouts are at their pinned commits
        afterwards, which in a dry run leaves out those it would have cloned
        or switched.

    Raises:
        CloneError: As soon as one clone fails. The checkouts readied before
            it are kept.
        SwitchError: As soon as one switch fails. The checkout stays at the
            commit it was at, and those readied before it are kept.
        GitError: If git cannot say which commit a new clone is at.
    """
    ready: list[SkillSource] = []
    for position, inspected in enumerate(unblocked, start=1):
        source = inspected.source
        step = f"[{position}/{len(unblocked)}] {source.name}"
        if inspected.pinned:
            surroundings.report(f"{step}: already cloned at {source.checkout}")
            ready.append(source)
            continue
        if dry_run and inspected.commit is None:
            route = f"{source.repository} into {source.checkout}"
            surroundings.report(f"{step}: would clone {route}")
            continue
        if dry_run:
            pin = f"{source.checkout} to {source.commit}"
            surroundings.report(f"{step}: would switch {pin}")
            continue
        commit = inspected.commit or _clone(step, source, surroundings)
        if commit != source.commit:
            _switch(step, source, surroundings)
        ready.append(source)
    return tuple(ready)
