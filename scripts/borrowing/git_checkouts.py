"""What borrowing needs from git: a clone, its origin and commit, what it ignores.

``Git`` is the interface borrowing depends on. ``SubprocessGit``, in
``subprocess_git``, is the adapter that runs the real git; a test can stand
another in its place.
"""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol


class CloneError(RuntimeError):
    """A repository could not be cloned."""


class GitError(RuntimeError):
    """Git could not answer what it was asked."""


class SwitchError(RuntimeError):
    """A checkout could not be put at a commit."""


class Git(Protocol):
    """The six things borrowing needs from git."""

    def origin_of(self, checkout: Path) -> str | None:
        """Return the repository ``checkout`` was cloned from, if it is a checkout.

        Raises:
            GitError: If git could not be asked.
        """

    def clone(self, repository: str, branch: str, checkout: Path) -> None:
        """Clone ``branch`` of ``repository`` into ``checkout``.

        Raises:
            CloneError: If the repository could not be cloned.
        """

    def commit_of(self, checkout: Path) -> str:
        """Return the full hash of the commit ``checkout`` is at.

        Raises:
            GitError: If git could not be asked, or it is at no commit.
        """

    def switch_to(self, checkout: Path, commit: str) -> None:
        """Put ``checkout`` at ``commit``, fetching it from the origin if need be.

        Raises:
            SwitchError: If the commit could not be fetched or checked out.
        """

    def restore(self, checkout: Path, paths: Sequence[str]) -> None:
        """Put the files at ``paths`` inside ``checkout`` back as its commit has them.

        Raises:
            GitError: If git could not be asked, or a file is not one it tracks.
        """

    def unignored(self, checkout: Path, paths: Sequence[str]) -> tuple[str, ...]:
        """List the ``paths`` inside ``checkout`` that git would not ignore.

        Raises:
            GitError: If git could not be asked.
        """
