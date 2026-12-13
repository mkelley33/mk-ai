"""What borrowing needs from git: a clone, its origin and commit, what it ignores.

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


class SwitchError(RuntimeError):
    """A checkout could not be put at a commit."""


class Git(Protocol):
    """The five things borrowing needs from git."""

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

    def unignored(self, checkout: Path, paths: Sequence[str]) -> tuple[str, ...]:
        """List the ``paths`` inside ``checkout`` that git would not ignore.

        Raises:
            GitError: If git could not be asked.
        """


def _answer(checkout: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """Run git in ``checkout`` and give what it said, whatever its exit status.

    Raises:
        GitError: If git cannot be run.
    """
    try:
        return subprocess.run(
            ["git", "-C", str(checkout), *arguments],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise GitError(f"git could not be run: {error}") from error


def _failure(step: str, completed: subprocess.CompletedProcess[str]) -> str:
    """Word a git command that failed: its exit status and what it complained of."""
    return f"git {step} exited with status {completed.returncode}: " + (
        completed.stderr.strip()
    )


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

    def commit_of(self, checkout: Path) -> str:
        """Return the commit a checkout is at.

        Args:
            checkout: The root folder of the checkout to ask.

        Returns:
            The full hash of the commit checked out there.

        Raises:
            GitError: If git cannot be run, or no commit is checked out.
        """
        completed = _answer(checkout, "rev-parse", "--verify", "HEAD^{commit}")
        if completed.returncode != 0:
            raise GitError(f"{checkout} has no commit checked out")
        return completed.stdout.strip()

    def switch_to(self, checkout: Path, commit: str) -> None:
        """Check a commit out, without moving any branch to it.

        A commit the checkout lacks is fetched from its origin first. A clone
        of one commit gets only that commit; a clone with its whole history
        keeps it whole. Git itself refuses a switch that would overwrite a
        change not yet committed, and every other such change is kept.

        Args:
            checkout: The root folder of the checkout to switch.
            commit: The full hash of the commit to put it at.

        Raises:
            SwitchError: If git cannot be run, the origin does not have the
                commit, or git refuses the switch. The checkout is then at
                the commit it was at.
        """
        try:
            if _answer(checkout, "cat-file", "-e", f"{commit}^{{commit}}").returncode:
                shallow = _answer(checkout, "rev-parse", "--is-shallow-repository")
                depth = ("--depth=1",) if shallow.stdout.strip() == "true" else ()
                fetched = _answer(checkout, "fetch", *depth, ORIGIN, commit)
                if fetched.returncode != 0:
                    raise SwitchError(_failure("fetch", fetched))
            switched = _answer(checkout, "switch", "--detach", commit)
        except GitError as error:
            raise SwitchError(str(error)) from error
        if switched.returncode != 0:
            raise SwitchError(_failure("switch", switched))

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
