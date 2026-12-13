"""The checkouts of the skill sources: what occupies each of them.

Before anything is cloned, the checkout folder of every skill source is
inspected: it is free, it holds the clone of that skill source, or something
else is in the way. A checkout is ready to be read once it is cloned and at the
commit its skill source is pinned to; ``checkout_readying`` makes the others so.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from borrowing.git_checkouts import Git
from borrowing.skill_sources import SkillSource
from shared.result import CONFLICT_LABEL, refusal


@dataclass(frozen=True)
class UnblockedSource:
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

    unblocked: tuple[UnblockedSource, ...]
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


def _inspect_checkout(source: SkillSource, git: Git) -> UnblockedSource | _Blocked:
    """Report whether a skill source's checkout is missing, cloned, or blocked."""
    checkout = source.checkout
    if not checkout.exists() and not checkout.is_symlink():
        return UnblockedSource(source, commit=None)
    if not checkout.is_dir():
        return _Blocked(f"{checkout} is not a folder")
    origin = git.origin_of(checkout)
    if origin is None:
        return _Blocked(f"{checkout} is not a checkout of {source.repository}")
    if origin != source.repository:
        return _Blocked(
            f"{checkout} is a checkout of {origin}, not {source.repository}"
        )
    return UnblockedSource(source, commit=git.commit_of(checkout))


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
            if isinstance(inspection, UnblockedSource)
        ),
        blockers=tuple(
            inspection.blocker
            for inspection in inspections
            if isinstance(inspection, _Blocked)
        ),
    )
