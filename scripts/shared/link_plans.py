"""Symbolic links that are planned together and never replace anything.

A link is never created over something else. Planning a set of links says, for
each one, whether its destination is free, already holds a link that leads to
its target, or is blocked, and by what, without creating anything. A plan with
a conflict is refused whole; a plan without one can be carried out and reported.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from shared.links import Blocked, Inspection, Link, inspect_link
from shared.result import CONFLICT_LABEL, refusal

REFUSAL_HEADING = "Nothing was linked. Move these out of the way and run it again:"


class LinkError(RuntimeError):
    """A link could not be created."""


def _target_clashes(links: Sequence[Link]) -> tuple[str, ...]:
    """Describe every destination that links with different targets share."""
    targets: dict[Path, list[Path]] = {}
    for link in links:
        targets.setdefault(link.destination, []).append(link.target)
    return tuple(
        f"{destination} cannot link to both "
        + " and ".join(str(target) for target in clashing)
        for destination, clashing in targets.items()
        if len(clashing) > 1
    )


@dataclass(frozen=True)
class LinkPlan:
    """What creating a set of links would do, worked out before creating any.

    Attributes:
        inspections: Each distinct link asked for, in the order asked, with
            the state its destination was in when the plan was made.
    """

    inspections: tuple[Inspection, ...]

    @property
    def links(self) -> tuple[Link, ...]:
        """The links the plan covers."""
        return tuple(inspection.link for inspection in self.inspections)

    @property
    def conflicts(self) -> tuple[str, ...]:
        """What stands in the way, one line each.

        There is one for each destination two of the links want for different
        targets, then one for each destination that is blocked. It is empty
        when every link that is not in place yet can be created.
        """
        blockers = (
            inspection.blocker
            for inspection in self.inspections
            if isinstance(inspection, Blocked)
        )
        return tuple(dict.fromkeys((*_target_clashes(self.links), *blockers)))

    @property
    def refusal(self) -> tuple[str, ...]:
        """The lines that refuse the plan: a heading and its conflicts, or none."""
        return refusal(REFUSAL_HEADING, CONFLICT_LABEL, self.conflicts)

    def lines(self, *, dry_run: bool) -> tuple[str, ...]:
        """Report each link with the full paths of its destination and target.

        Args:
            dry_run: Word a link that is not in place as one that would be
                created, not one that was.

        Returns:
            One line per link, in the order the links were asked for.
        """
        verb = "would link" if dry_run else "linked"
        return tuple(
            f"{'already linked' if inspection.in_place else verb}: "
            f"{inspection.link.destination} -> {inspection.link.target}"
            for inspection in self.inspections
        )


def plan_links(links: Sequence[Link]) -> LinkPlan:
    """Work out what creating ``links`` would do, without creating any.

    Args:
        links: The links wanted. One listed twice counts once.

    Returns:
        The plan. It has a conflict for each destination that holds something
        other than its link, or lies under something that is not a folder,
        and for each destination two of the links want for different targets.
    """
    return LinkPlan(tuple(inspect_link(link) for link in dict.fromkeys(links)))


def create_links(plan: LinkPlan) -> None:
    """Create every link of ``plan`` that was not in place when it was made.

    Missing folders above a link are created with it. Links already in place
    are left as they are, so carrying out the same plan twice is safe.

    Args:
        plan: A plan without conflicts.

    Raises:
        ValueError: If the plan has a conflict, in which case nothing is
            created: a plan with a conflict is refused whole.
        LinkError: If a link cannot be created after all, for example
            because its folder may not be written to. The error names the
            link. The links created before it stay, and carrying out a new
            plan creates the rest.
    """
    if plan.conflicts:
        raise ValueError("a plan with a conflict creates no links")
    for inspection in plan.inspections:
        if inspection.in_place:
            continue
        link = inspection.link
        try:
            link.destination.parent.mkdir(parents=True, exist_ok=True)
            link.destination.symlink_to(link.target)
        except OSError as error:
            raise LinkError(
                f"{link.destination} could not be created: {error}"
            ) from error
