"""The skill sources a checkout borrows from, and the skills each one names.

A skill source says where its repository is cloned from and to, which commit
it is pinned to, and which folders of its checkout are the skills to borrow.
The manifest that lists the skill sources is read in ``manifest``.
"""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Self

ANY_FOLDER = "*"


class ManifestError(ValueError):
    """The list of skill sources cannot be used as written."""


@dataclass(frozen=True)
class SkillsEntry:
    """One entry of a skill source's skills: a skill folder, or all in a folder.

    Attributes:
        written: The skills entry as the manifest wrote it, used in reports.
        folder: A path inside the checkout: the skill folder itself, or the
            folder whose skill folders are meant.
        every_folder_inside: Whether it stands for each skill folder
            directly inside ``folder``, not for ``folder`` itself.
    """

    written: str
    folder: PurePosixPath
    every_folder_inside: bool

    @classmethod
    def parse(cls, written: object) -> Self:
        """Read a skills entry: a folder inside the checkout, or ``folder/*``.

        Args:
            written: The skills entry as the manifest wrote it.

        Returns:
            The skills entry, knowing which of the two kinds it is.

        Raises:
            ManifestError: If it is not a path that stays inside the checkout,
                or has a star anywhere but as its whole last part.
        """
        if not isinstance(written, str):
            raise ManifestError(f"{written!r} is not a path inside the checkout")
        path = PurePosixPath(written)
        if not path.parts or path.is_absolute() or ".." in path.parts:
            raise ManifestError(f"{written!r} is not a path inside the checkout")
        every_folder_inside = path.name == ANY_FOLDER
        folder = path.parent if every_folder_inside else path
        if ANY_FOLDER in str(folder):
            raise ManifestError(f"{written!r} may only end in '/{ANY_FOLDER}'")
        return cls(written, folder, every_folder_inside)


@dataclass(frozen=True)
class SkillSource:
    """A third-party repository, and which of its folders are skills to borrow.

    Attributes:
        name: The label the skill source is reported under.
        repository: The URL its checkout is cloned from.
        branch: The branch to clone.
        commit: The full hash of the commit its checkout is pinned to.
        checkout: The folder its clone lives in.
        skills: Which folders of the checkout are the skills to borrow.
        exceptions: Names of skill folders to leave out of what ``skills``
            matches.
        renames: Names of skill folders, each paired with the name its skill
            is borrowed under instead.
    """

    name: str
    repository: str
    branch: str
    commit: str
    checkout: Path
    skills: tuple[SkillsEntry, ...]
    exceptions: tuple[str, ...] = ()
    renames: tuple[tuple[str, str], ...] = ()

    def link_name(self, folder_name: str) -> str:
        """Give the name a skill folder is borrowed under: its own unless renamed."""
        return dict(self.renames).get(folder_name, folder_name)
