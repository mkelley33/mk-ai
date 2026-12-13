"""Real git for the tests that need a repository on the local disk."""

import os
import subprocess
from pathlib import Path


def run_git(folder: Path, *arguments: str) -> None:
    """Run real git in ``folder``, committing as a made-up author."""
    environment = os.environ | {
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    subprocess.run(
        ["git", "-C", str(folder), *arguments],
        check=True,
        capture_output=True,
        env=environment,
    )


def commit_at(folder: Path, revision: str = "HEAD") -> str:
    """Return the full hash of the commit ``revision`` names in ``folder``."""
    answered = subprocess.run(
        ["git", "-C", str(folder), "rev-parse", "--verify", f"{revision}^{{commit}}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return answered.stdout.strip()
