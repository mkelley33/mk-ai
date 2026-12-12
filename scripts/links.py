"""Symbolic links, and what already occupies the place one would go.

A link is never created over something else: inspecting one says whether its
destination is free, already holds that very link, or is blocked, and by what.
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


@dataclass(frozen=True)
class Link:
    """A symbolic link to create: where it lives and what it stores."""

    destination: Path
    target: Path


class LinkState(Enum):
    """What currently occupies a link's destination."""

    MISSING = "missing"
    LINKED = "linked"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class Inspection:
    """The state of one link's destination, with the blocker if there is one."""

    link: Link
    state: LinkState
    blocker: str = ""


def _blocking_ancestor(destination: Path) -> Path | None:
    """Find the nearest existing ancestor if it cannot hold ``destination``."""
    for ancestor in destination.parents:
        if ancestor.is_symlink() or ancestor.exists():
            return None if ancestor.is_dir() else ancestor
    return None


def inspect_link(link: Link) -> Inspection:
    """Report whether ``link`` is missing, already in place, or blocked."""
    destination = link.destination
    ancestor = _blocking_ancestor(destination)
    if ancestor is not None:
        return Inspection(link, LinkState.BLOCKED, f"{ancestor} is not a directory")
    if destination.is_symlink():
        stored = destination.readlink()
        if stored == link.target:
            return Inspection(link, LinkState.LINKED)
        return Inspection(
            link, LinkState.BLOCKED, f"{destination} is a link to {stored}"
        )
    if destination.is_dir():
        return Inspection(link, LinkState.BLOCKED, f"{destination} is a directory")
    if destination.exists():
        return Inspection(link, LinkState.BLOCKED, f"{destination} is a file")
    return Inspection(link, LinkState.MISSING)
