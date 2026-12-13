"""A symbolic link, and what occupies the place it belongs in.

Inspecting a link says whether its destination is free, already holds a link
that leads to its target, or is blocked, and by what. It only reads: nothing
is created, and what is in the way is never replaced.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Link:
    """A symbolic link to create: where it lives and what it stores."""

    destination: Path
    target: Path


@dataclass(frozen=True)
class Unblocked:
    """A link whose destination is free, or already holds the link.

    Attributes:
        link: The link.
        in_place: Whether its destination already holds it. If not, it is yet
            to be created.
    """

    link: Link
    in_place: bool


@dataclass(frozen=True)
class Blocked:
    """A link whose destination holds something else, or cannot exist.

    Attributes:
        link: The link.
        blocker: What is in its way.
    """

    link: Link
    blocker: str

    @property
    def in_place(self) -> bool:
        """A blocked link is never in place."""
        return False


# What occupies a link's destination. Only a blocked link has a blocker, and
# only one that is not blocked can be in place. Either kind can be asked
# whether it is in place, so only what needs the blocker tells them apart.
type Inspection = Unblocked | Blocked


def _blocking_ancestor(destination: Path) -> Path | None:
    """Find the nearest existing ancestor if it cannot hold ``destination``."""
    for ancestor in destination.parents:
        if ancestor.is_symlink() or ancestor.exists():
            return None if ancestor.is_dir() else ancestor
    return None


def _leads_to(destination: Path, target: Path) -> bool:
    """Tell whether the link at ``destination`` leads to ``target``.

    A link made by hand can spell its target another way, such as relative to
    its own folder. It is in place all the same, so both ends are followed to
    where they really are before they are compared. A relative path is
    followed from the folder of the link, as the link itself is, and never
    from the folder the script happens to be run in.
    """
    stored = destination.readlink()
    if stored == target:
        return True
    folder = destination.parent
    return (folder / stored).resolve() == (folder / target).resolve()


def inspect_link(link: Link) -> Inspection:
    """Report whether ``link`` is missing, already in place, or blocked."""
    destination = link.destination
    ancestor = _blocking_ancestor(destination)
    if ancestor is not None:
        return Blocked(link, f"{ancestor} is not a directory")
    if destination.is_symlink():
        if _leads_to(destination, link.target):
            return Unblocked(link, in_place=True)
        return Blocked(link, f"{destination} is a link to {destination.readlink()}")
    if destination.is_dir():
        return Blocked(link, f"{destination} is a directory")
    if destination.exists():
        return Blocked(link, f"{destination} is a file")
    return Unblocked(link, in_place=False)
