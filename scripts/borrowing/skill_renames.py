"""Borrowed skills that go by another name than their folder's.

A skill source can rename a skill it offers. The skill is then linked under
its new name, its skill file is changed to give that name, and a link it had
under its folder's name is removed. Planning the renames only reads; they are
carried out in ``carrying_out``.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from borrowing.skill_offers import Offer, offer_of
from borrowing.skill_sources import SkillSource
from shared.checkout import DISABLED_SKILL_FILE, SKILL_FILE, holds_skill, skills_folder
from shared.links import Link, inspect_link

# A skill file opens with front matter between two of these lines.
FRONT_MATTER_FENCE = "---"
# The front matter line that names the skill starts with this.
NAME_FIELD = "name:"


class RenameError(RuntimeError):
    """A borrowed skill could not be renamed."""


def _with_name(text: str, name: str) -> str | None:
    """Give the text of a skill file with its front matter naming ``name``.

    Only the line that names the skill changes, and it keeps its line ending.

    Returns:
        The text, or ``None`` when no front matter of it names the skill.
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != FRONT_MATTER_FENCE:
        return None
    for position, line in enumerate(lines[1:], start=1):
        if line.strip() == FRONT_MATTER_FENCE:
            return None
        if line.startswith(NAME_FIELD):
            ending = line[len(line.rstrip("\r\n")) :]
            lines[position] = f"{NAME_FIELD} {name}{ending}"
            return "".join(lines)
    return None


def _renamed_text(skill_file: Path, name: str) -> tuple[str, str]:
    """Read a skill file, and give its text as it is and as it names ``name``.

    Raises:
        RenameError: If the file cannot be read, or names no skill.
    """
    try:
        text = skill_file.read_text(encoding="utf-8", newline="")
    except UnicodeDecodeError as error:
        raise RenameError(f"{skill_file} is not UTF-8 text") from error
    except OSError as error:
        raise RenameError(f"{skill_file} cannot be read: {error.strerror}") from error
    renamed = _with_name(text, name)
    if renamed is None:
        raise RenameError(f"{skill_file} has no {NAME_FIELD!r} line to change")
    return text, renamed


@dataclass(frozen=True)
class SkillRename:
    """A borrowed skill that goes by another name than its folder's.

    Attributes:
        skill_file: The skill file that is to name the skill by its new name.
        name: The new name.
        in_place: Whether the skill file already gave that name when the
            rename was planned.
        stale_link: The link the skill had under its folder's name when the
            rename was planned, or ``None`` if it had none.
    """

    skill_file: Path
    name: str
    in_place: bool
    stale_link: Link | None

    def lines(self, *, dry_run: bool) -> tuple[str, ...]:
        """Report the rename, and the link under the old name if there is one."""
        renamed = "would rename" if dry_run else "renamed"
        verb = "already renamed" if self.in_place else renamed
        lines = [f"{verb}: {self.skill_file} now names {self.name}"]
        if self.stale_link is not None:
            unlinked = "would unlink" if dry_run else "unlinked"
            destination = self.stale_link.destination
            lines.append(f"{unlinked}: {destination} (now {self.name})")
        return tuple(lines)

    def rename_skill(self) -> None:
        """Make the skill file name the skill by its new name.

        A file that already does is left as it is, so doing it twice is safe.

        Raises:
            RenameError: If the file cannot be read or written, or no longer
                names a skill. It is then left as it was.
        """
        text, renamed = _renamed_text(self.skill_file, self.name)
        if renamed == text:
            return
        try:
            self.skill_file.write_text(renamed, encoding="utf-8", newline="")
        except OSError as error:
            raise RenameError(
                f"{self.skill_file} cannot be written: {error.strerror}"
            ) from error

    def remove_stale_link(self) -> None:
        """Remove the link the skill had under its folder's name.

        It is removed only if it still leads to the skill's folder: whatever
        else has taken its place since the rename was planned is left alone.

        Raises:
            RenameError: If the link cannot be removed.
        """
        if self.stale_link is None or not inspect_link(self.stale_link).in_place:
            return
        try:
            self.stale_link.destination.unlink()
        except OSError as error:
            raise RenameError(
                f"{self.stale_link.destination} cannot be unlinked: {error.strerror}"
            ) from error


@dataclass(frozen=True)
class RenamePlan:
    """The renames a run would make, decided before any of them is made.

    Attributes:
        renames: The skills to borrow under another name, in the order their
            skill sources offer them.
        refusal: The lines that say which skills cannot be renamed, or none.
    """

    renames: tuple[SkillRename, ...]
    refusal: tuple[str, ...]

    def lines(self, *, dry_run: bool) -> tuple[str, ...]:
        """Report every rename, and every link under an old name."""
        return tuple(
            line for rename in self.renames for line in rename.lines(dry_run=dry_run)
        )


def _skill_file(folder: Path) -> Path:
    """Give the file that names the skill in ``folder``, enabled or disabled."""
    return folder / (SKILL_FILE if holds_skill(folder) else DISABLED_SKILL_FILE)


def _renamed_folders(offer: Offer) -> tuple[tuple[Path, str], ...]:
    """Pair each skill folder an offer borrows under another name with it."""
    names = (
        (folder, offer.source.link_name(folder.name)) for folder in offer.to_borrow
    )
    return tuple((folder, name) for folder, name in names if name != folder.name)


def _plan_rename(checkout: Path, folder: Path, name: str) -> SkillRename:
    """Decide what renaming the skill in ``folder`` to ``name`` would do.

    Raises:
        RenameError: If its skill file cannot be read, or names no skill.
    """
    skill_file = _skill_file(folder)
    text, renamed = _renamed_text(skill_file, name)
    old_link = Link(skills_folder(checkout) / folder.name, folder)
    return SkillRename(
        skill_file=skill_file,
        name=name,
        in_place=renamed == text,
        stale_link=old_link if inspect_link(old_link).in_place else None,
    )


def plan_renames(checkout: Path, offers: Sequence[Offer]) -> RenamePlan:
    """Decide which skills a run would rename, reading only.

    Args:
        checkout: The root folder of the primary checkout, whose skills folder
            may hold a link under a renamed skill's old name.
        offers: What each skill source offers whose checkout can be read.

    Returns:
        The renames, and a line of refusal for each skill whose skill file
        cannot be read or names no skill.
    """
    renames: list[SkillRename] = []
    refusal: list[str] = []
    for offer in offers:
        for folder, name in _renamed_folders(offer):
            try:
                renames.append(_plan_rename(checkout, folder, name))
            except RenameError as error:
                refusal.append(
                    f"Nothing was linked, because a skill cannot be renamed: {error}"
                )
    return RenamePlan(tuple(renames), tuple(refusal))


def renamed_skill_files(source: SkillSource) -> tuple[str, ...]:
    """List the skill files of a skill source that a rename may have changed.

    Args:
        source: The skill source, whose checkout must exist.

    Returns:
        The path of each one inside the checkout, as the checkout stands.
        None, without searching it, when the skill source renames nothing.

    Raises:
        UnsearchableError: If the checkout cannot be searched.
    """
    if not source.renames:
        return ()
    return tuple(
        _skill_file(folder).relative_to(source.checkout).as_posix()
        for folder, _ in _renamed_folders(offer_of(source))
    )
