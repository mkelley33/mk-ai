"""What a skill source offers: the skill folders its skills entries name.

An offer is read from a skill source's checkout, which must exist. It says
which skill folders to borrow, which were left out as exceptions, and which
skills entries, exceptions, and renames matched nothing.
"""

from dataclasses import dataclass
from pathlib import Path

from borrowing.skill_sources import SkillsEntry, SkillSource
from shared.checkout import holds_disabled_skill, holds_skill


class UnsearchableError(RuntimeError):
    """A folder of a skill source's checkout could not be searched for skills."""


@dataclass(frozen=True)
class Offer:
    """What a skill source offers: what its skills entries name in its checkout.

    Attributes:
        source: The skill source whose checkout was searched.
        to_borrow: The skill folders to borrow.
        left_out: The skill folders found but left out, as exceptions of
            the skill source.
        unmatched: The skills entries that found no skill folder.
        unused_exceptions: The exceptions that no skill folder found has,
            as a misspelt one would be.
        unused_renames: The skill folder names to rename that no skill folder
            to borrow has.
    """

    source: SkillSource
    to_borrow: tuple[Path, ...]
    left_out: tuple[Path, ...]
    unmatched: tuple[str, ...]
    unused_exceptions: tuple[str, ...]
    unused_renames: tuple[str, ...] = ()

    @property
    def missing_reasons(self) -> tuple[str, ...]:
        """Say which skills entries found no skill folder, one reason each."""
        return tuple(
            f"{self.source.name} has no skill folder matching {skills_entry!r} "
            f"in {self.source.checkout}"
            for skills_entry in self.unmatched
        )

    @property
    def left_out_lines(self) -> tuple[str, ...]:
        """Report each skill folder that was left out, with its full path."""
        return tuple(
            f"left out: {folder} (an exception of {self.source.name})"
            for folder in self.left_out
        )

    @property
    def unused_exception_lines(self) -> tuple[str, ...]:
        """Report each exception that left nothing out."""
        return tuple(
            f"nothing to leave out: {self.source.name} has no skill folder "
            f"named {name!r}"
            for name in self.unused_exceptions
        )

    @property
    def unused_rename_lines(self) -> tuple[str, ...]:
        """Report each rename that renamed nothing."""
        return tuple(
            f"nothing to rename: {self.source.name} has no skill folder named {name!r}"
            for name in self.unused_renames
        )


def _can_be_borrowed(folder: Path) -> bool:
    """Tell whether ``folder`` is a skill to borrow, enabled or disabled.

    A disabled skill is still borrowed, so that enabling it later needs no
    new link.
    """
    return holds_skill(folder) or holds_disabled_skill(folder)


def _matching_folders(
    source: SkillSource, skills_entry: SkillsEntry
) -> tuple[Path, ...]:
    """List the skill folders one skills entry names in a cloned checkout."""
    folder = source.checkout / skills_entry.folder
    if not skills_entry.every_folder_inside:
        return (folder,) if _can_be_borrowed(folder) else ()
    if not folder.is_dir():
        return ()
    try:
        children = sorted(folder.iterdir())
    except OSError as error:
        raise UnsearchableError(f"{folder} could not be searched: {error}") from error
    return tuple(child for child in children if _can_be_borrowed(child))


def offer_of(source: SkillSource) -> Offer:
    """Find the skill folders a skill source offers. Its checkout must exist.

    Args:
        source: The skill source whose checkout is searched.

    Returns:
        What its skills entries name there, with the exceptions told apart.

    Raises:
        UnsearchableError: If a folder to search every folder of cannot be
            listed.
    """
    matched: list[Path] = []
    unmatched: list[str] = []
    for skills_entry in source.skills:
        matches = _matching_folders(source, skills_entry)
        matched.extend(matches)
        if not matches:
            unmatched.append(skills_entry.written)
    # Two entries can name one folder; it is still one skill.
    distinct = tuple(dict.fromkeys(matched))
    names = {folder.name for folder in distinct}
    to_borrow = tuple(f for f in distinct if f.name not in source.exceptions)
    borrowed = {folder.name for folder in to_borrow}
    return Offer(
        source=source,
        to_borrow=to_borrow,
        left_out=tuple(f for f in distinct if f.name in source.exceptions),
        unmatched=tuple(unmatched),
        unused_exceptions=tuple(n for n in source.exceptions if n not in names),
        unused_renames=tuple(n for n, _ in source.renames if n not in borrowed),
    )
