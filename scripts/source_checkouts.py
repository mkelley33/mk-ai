"""The checkouts of the skill sources: what occupies each, and cloning the rest.

Before anything is cloned, the checkout folder of every skill source is
inspected: it is free, it holds the clone of that skill source, or something
else is in the way. The free ones are then cloned, one reported step each,
through the surroundings a run is handed.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from git_checkouts import CloneError, Git
from result import CONFLICT_LABEL, refusal
from skill_sources import SkillSource

type Clock = Callable[[], float]
type Report = Callable[[str], None]


@dataclass(frozen=True, kw_only=True)
class Surroundings:
    """What a run reaches outside itself through: git, the time, the screen.

    A run is handed the three together, and a test hands in stand-ins.

    Attributes:
        git: What clones a repository, names a checkout's origin, and says
            which paths git would not ignore.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each step of cloning as soon as it is known, so that
            it stays in order with git's own progress meter.
    """

    git: Git
    clock: Clock
    report: Report


@dataclass(frozen=True)
class _Unblocked:
    """A skill source whose checkout folder is free, or holds its clone.

    Attributes:
        source: The skill source.
        has_clone: Whether the clone is there. If not, it is yet to be made.
    """

    source: SkillSource
    has_clone: bool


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
    cloned.

    Attributes:
        unblocked: The skill sources whose checkout is free or cloned, in the
            order they were listed.
        blockers: What is in the way of the checkout of each of the others.
    """

    unblocked: tuple[_Unblocked, ...]
    blockers: tuple[str, ...]

    @property
    def cloned(self) -> tuple[SkillSource, ...]:
        """The skill sources whose checkouts are there to be read."""
        return tuple(
            unblocked.source for unblocked in self.unblocked if unblocked.has_clone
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
        return _Unblocked(source, has_clone=False)
    if not checkout.is_dir():
        return _Blocked(f"{checkout} is not a folder")
    origin = git.origin_of(checkout)
    if origin is None:
        return _Blocked(f"{checkout} is not a checkout of {source.repository}")
    if origin != source.repository:
        return _Blocked(
            f"{checkout} is a checkout of {origin}, not {source.repository}"
        )
    return _Unblocked(source, has_clone=True)


def inspect_checkouts(sources: Sequence[SkillSource], git: Git) -> Checkouts:
    """Report what occupies the checkout folder of each skill source.

    Args:
        sources: The skill sources to borrow from.
        git: What names the origin of a checkout that is already there.

    Returns:
        The skill sources whose checkout is free or cloned, and what is in the
        way of each of the others.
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


def clone_missing(
    unblocked: Sequence[_Unblocked], surroundings: Surroundings, *, dry_run: bool
) -> tuple[SkillSource, ...]:
    """Clone every missing checkout, reporting one numbered step per source.

    Args:
        unblocked: The skill sources whose checkout is free or cloned.
        surroundings: The git that clones, the clock that times each clone,
            and what receives each step.
        dry_run: Report each clone that would be made without making it.

    Returns:
        The skill sources whose checkouts exist afterwards, which in a dry run
        leaves out those it would have cloned.

    Raises:
        CloneError: As soon as one clone fails, naming its step and how long
            it took. The checkouts cloned before it are kept.
    """
    git, clock, report = surroundings.git, surroundings.clock, surroundings.report
    cloned: list[SkillSource] = []
    for position, inspected in enumerate(unblocked, start=1):
        source = inspected.source
        step = f"[{position}/{len(unblocked)}] {source.name}"
        if inspected.has_clone:
            report(f"{step}: already cloned at {source.checkout}")
            cloned.append(source)
            continue
        route = f"{source.repository} into {source.checkout}"
        if dry_run:
            report(f"{step}: would clone {route}")
            continue
        report(f"{step}: cloning {route}")
        started = clock()
        try:
            git.clone(source.repository, source.branch, source.checkout)
        except CloneError as error:
            took = elapsed(clock() - started)
            raise CloneError(f"{step}: clone failed after {took}: {error}") from error
        report(f"{step}: cloned in {elapsed(clock() - started)}")
        cloned.append(source)
    return tuple(cloned)
