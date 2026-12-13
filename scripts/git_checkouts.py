"""What borrowing needs from git: a checkout's origin, a clone, what it ignores.

``Git`` is the interface borrowing depends on. ``SubprocessGit`` is the adapter
that runs the real git; a test can stand another in its place.
"""

import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from checkout import GIT_ENTRY

# The name a clone gives the repository it came from, whatever the person's
# own git settings would call it, so that the clone can be recognised later.
ORIGIN = "origin"

# The exit statuses with which `git check-ignore` answers; any other is a failure.
IGNORES_SOME = 0
IGNORES_NONE = 1


class CloneError(RuntimeError):
    """A repository could not be cloned."""


class GitError(RuntimeError):
    """Git could not answer what it was asked."""


class Git(Protocol):
    """The three things borrowing needs from git."""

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

    def unignored(self, checkout: Path, paths: Sequence[str]) -> tuple[str, ...]:
        """List the ``paths`` inside ``checkout`` that git would not ignore.

        Raises:
            GitError: If git could not be asked.
        """


class SubprocessGit:
    """Git run as a subprocess, with its own progress meter left on screen."""

    def origin_of(self, checkout: Path) -> str | None:
        """Return the repository ``checkout`` was cloned from.

        Args:
            checkout: The folder to ask about.

        Returns:
            The URL of its ``origin`` remote as the checkout stores it, which
            is the URL it was cloned from, or ``None`` when the folder is not
            the root of a checkout or has no such remote.

        Raises:
            GitError: If git cannot be run.
        """
        # Without this, git would answer for whatever checkout encloses the folder.
        if not (checkout / GIT_ENTRY).exists():
            return None
        # `git remote get-url` would answer with the URL as a `url.*.insteadOf`
        # rule rewrites it, which is not the URL a manifest names.
        try:
            completed = subprocess.run(
                [
                    "git",
                    "-C",
                    str(checkout),
                    "config",
                    "--local",
                    "--get",
                    f"remote.{ORIGIN}.url",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as error:
            raise GitError(f"git could not be run: {error}") from error
        if completed.returncode != 0:
            return None
        return completed.stdout.strip() or None

    def clone(self, repository: str, branch: str, checkout: Path) -> None:
        """Clone the latest commit of ``branch`` of ``repository``.

        Git writes its progress meter straight to the terminal while it runs.

        Args:
            repository: The URL to clone from.
            branch: The branch to check out.
            checkout: The folder to clone into, which must not exist yet.

        Raises:
            CloneError: If git cannot be run or exits with a failure status.
        """
        command = [
            "git",
            "clone",
            "--progress",
            "--depth=1",
            f"--origin={ORIGIN}",
            f"--branch={branch}",
            "--",
            repository,
            str(checkout),
        ]
        try:
            completed = subprocess.run(command, check=False)
        except OSError as error:
            raise CloneError(f"git could not be run: {error}") from error
        if completed.returncode != 0:
            raise CloneError(f"git clone exited with status {completed.returncode}")

    def unignored(self, checkout: Path, paths: Sequence[str]) -> tuple[str, ...]:
        """List the paths that git would not ignore, by every rule it knows.

        Git is the judge, not the text of one ignore file: a rule that takes a
        path back out can be spelled many ways, and can sit in another file.
        A path git already tracks is not ignored either, whatever the rules
        say.

        Args:
            checkout: The root folder of the repository to ask.
            paths: Paths inside it, relative to it. They need not exist.

        Returns:
            Those git does not ignore, in the order asked. None when the
            folder holds no git data, since nothing there can be tracked.

        Raises:
            GitError: If git cannot be run, or the git data of ``checkout``
                is not a repository git can read.
        """
        if not paths or not (checkout / GIT_ENTRY).exists():
            return ()
        command = ["git", "-C", str(checkout), "check-ignore", "--stdin"]
        try:
            completed = subprocess.run(
                [*command, "-z"],
                input="".join(f"{path}\0" for path in paths),
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as error:
            raise GitError(f"git could not be run: {error}") from error
        if completed.returncode not in (IGNORES_SOME, IGNORES_NONE):
            raise GitError(
                f"git check-ignore exited with status {completed.returncode}: "
                f"{completed.stderr.strip()}"
            )
        ignored = set(completed.stdout.split("\0"))
        return tuple(path for path in paths if path not in ignored)
