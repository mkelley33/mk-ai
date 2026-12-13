"""The checkouts of the skill sources: what occupies each, and readying them.

Before anything is cloned, the checkout folder of every skill source is
inspected: it is free, it holds the clone of that skill source, or something
else is in the way. A checkout is ready to be read once it is cloned and at the
commit its skill source is pinned to. Those that are not are cloned, switched,
or both, one reported step each, through the surroundings a run is handed.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from git_checkouts import CloneError, Git, SwitchError
from result import CONFLICT_LABEL, refusal
from skill_sources import SkillSource

type Clock = Callable[[], float]
type Report = Callable[[str], None]


@dataclass(frozen=True, kw_only=True)
class Surroundings:
    """What a run reaches outside itself through: git, the time, the screen.

    A run is handed the three together, and a test hands in stand-ins.

    Attributes:
        git: What clones a repository, names a checkout's origin and commit,
            switches it to another, and says which paths git would not ignore.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each step of cloning and switching as soon as it is
            known, so that it stays in order with git's own progress meter.
    """

    git: Git
    clock: Clock
    report: Report


@dataclass(frozen=True)
class _Unblocked:
    """A skill source whose checkout folder is free, or holds its clone.

    Attributes:
        source: The skill source.
        commit: The commit its clone is at, or ``None`` when the clone is yet
            to be made.
    """

    source: SkillSource
    commit: str | None

    @property
    def pinned(self) -> bool:
        """Whether the clone is there and at the commit the source is pinned to."""
        return self.commit == self.source.commit


@dataclass(frozen=True)
class _Blocked:
    """What is in the way of a skill source whose checkout folder is taken.

    Attributes:
        blocker: What its checkout folder holds instead of its clone.
    """

    blocker: str


@dataclass(frozen=True)
class Checkouts:
    """What occupies the checkout folder of every skill source.

    The blocked are told apart from the rest once, when this is made. Only a
    blocked one has a blocker, and only the others can be handed on to be
    readied.

    Attributes:
        unblocked: The skill sources whose checkout is free or cloned, in the
            order they were listed.
        blockers: What is in the way of the checkout of each of the others.
    """

    unblocked: tuple[_Unblocked, ...]
    blockers: tuple[str, ...]

    @property
    def ready(self) -> tuple[SkillSource, ...]:
        """The skill sources whose checkouts are at their pinned commits."""
        return tuple(
            unblocked.source for unblocked in self.unblocked if unblocked.pinned
        )

    @property
    def to_switch(self) -> tuple[SkillSource, ...]:
        """The skill sources whose clones are at another commit than the pinned."""
        return tuple(
            unblocked.source
            for unblocked in self.unblocked
            if unblocked.commit is not None and not unblocked.pinned
        )

    @property
    def refusal(self) -> tuple[str, ...]:
        """The lines that refuse the run, or none when no checkout is blocked."""
        return refusal(
            "Nothing was cloned or linked. Move these out of the way and run it again:",
            CONFLICT_LABEL,
            self.blockers,
        )


def _inspect_checkout(source: SkillSource, git: Git) -> _Unblocked | _Blocked:
    """Report whether a skill source's checkout is missing, cloned, or blocked."""
    checkout = source.checkout
    if not checkout.exists() and not checkout.is_symlink():
        return _Unblocked(source, commit=None)
    if not checkout.is_dir():
        return _Blocked(f"{checkout} is not a folder")
    origin = git.origin_of(checkout)
    if origin is None:
        return _Blocked(f"{checkout} is not a checkout of {source.repository}")
    if origin != source.repository:
        return _Blocked(
            f"{checkout} is a checkout of {origin}, not {source.repository}"
        )
    return _Unblocked(source, commit=git.commit_of(checkout))


def inspect_checkouts(sources: Sequence[SkillSource], git: Git) -> Checkouts:
    """Report what occupies the checkout folder of each skill source.

    Args:
        sources: The skill sources to borrow from.
        git: What names the origin and the commit of a checkout that is
            already there.

    Returns:
        The skill sources whose checkout is free or cloned, and what is in the
        way of each of the others.

    Raises:
        GitError: If git could not be asked about a checkout.
    """
    inspections = tuple(_inspect_checkout(source, git) for source in sources)
    return Checkouts(
        unblocked=tuple(
            inspection
            for inspection in inspections
            if isinstance(inspection, _Unblocked)
        ),
        blockers=tuple(
            inspection.blocker
            for inspection in inspections
            if isinstance(inspection, _Blocked)
        ),
    )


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

    Raises:
        SwitchError: If the switch fails, naming its step.
    """
    target = f"{source.checkout} to {source.commit}"
    try:
        surroundings.git.switch_to(source.checkout, source.commit)
    except SwitchError as error:
        raise SwitchError(f"{step}: could not switch {target}: {error}") from error
    surroundings.report(f"{step}: switched {target}")


def ready_checkouts(
    unblocked: Sequence[_Unblocked], surroundings: Surroundings, *, dry_run: bool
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
