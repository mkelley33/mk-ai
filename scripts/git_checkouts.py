"""What borrowing needs from git: where a checkout came from, and cloning one.

``Git`` is the interface borrowing depends on. ``SubprocessGit`` is the adapter
that runs the real git; a test can stand another in its place.
"""

import subprocess
from pathlib import Path
from typing import Protocol

from checkout import GIT_ENTRY

# The name a clone gives the repository it came from, whatever the person's
# own git settings would call it, so that the clone can be recognised later.
ORIGIN = "origin"


class CloneError(RuntimeError):
    """A repository could not be cloned."""


class Git(Protocol):
    """The two things borrowing needs from git."""

    def origin_of(self, checkout: Path) -> str | None:
        """Return the repository ``checkout`` was cloned from, if it is a checkout."""

    def clone(self, repository: str, branch: str, checkout: Path) -> None:
        """Clone ``branch`` of ``repository`` into ``checkout``.

        Raises:
            CloneError: If the repository could not be cloned.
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
        """
        # Without this, git would answer for whatever checkout encloses the folder.
        if not (checkout / GIT_ENTRY).exists():
            return None
        # `git remote get-url` would answer with the URL as a `url.*.insteadOf`
        # rule rewrites it, which is not the URL a manifest names.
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
