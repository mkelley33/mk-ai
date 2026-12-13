"""Borrow third-party skills: clone their skill sources and link them in.

Borrowing reads the skill sources listed in ``scripts/third-party-skills.json``,
clones each one this machine does not have yet, puts each checkout at the commit
its entry pins, and makes its skills appear in this checkout's skills folder as
symbolic links that git ignores. Nothing is copied. A checkout that is already
at its pinned commit is left exactly as it is, and none is ever pulled. A skill
its entry renames is linked under the new name, and its skill file is changed
to give that name.

Run it from the primary checkout, never from a linked worktree:

    uv run python scripts/mk_ai.py borrow [--dry-run] [--home PATH]

Borrowing never replaces anything: if anything already occupies a checkout's
folder or a link's path it reports every conflict on the error stream, clones
and switches nothing, creates no link, and exits with status 1.
"""

from pathlib import Path

from borrowing.checkout_readying import Surroundings
from borrowing.endings import stopped_result
from borrowing.manifest import parse_manifest
from borrowing.run import borrow_skills
from borrowing.skill_sources import ManifestError
from shared.checkout import worktree_refusal
from shared.result import Result


def run(
    checkout: Path,
    home: Path,
    manifest: Path,
    surroundings: Surroundings,
    *,
    dry_run: bool = False,
) -> Result:
    """Borrow the skills of every skill source listed in a manifest file.

    Args:
        checkout: The root folder of the checkout the command is run from.
        home: The person's home folder.
        manifest: The file listing the skill sources.
        surroundings: The git, the clock, and what receives each step of
            cloning as soon as it is known.
        dry_run: Report what would change without changing anything.

    Returns:
        The exit code and the lines to report, as ``borrow_skills`` describes.
        Running from a linked worktree is refused, because the links would be
        created where no agent home looks and would vanish with the worktree.
        A manifest that cannot be read or used is refused too. Like every run
        that is stopped, these end with how long the run took.
    """
    started = surroundings.clock()
    wrong_checkout = worktree_refusal(checkout)
    if wrong_checkout:
        return stopped_result(wrong_checkout, surroundings, started)
    try:
        text = manifest.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        unreadable = (
            f"Cannot read the skill sources in {manifest}: it is not UTF-8 text"
        )
        return stopped_result((unreadable,), surroundings, started)
    except OSError as error:
        unreadable = f"Cannot read the skill sources in {manifest}: {error}"
        return stopped_result((unreadable,), surroundings, started)
    try:
        sources = parse_manifest(text, home)
    except ManifestError as error:
        unusable = f"Cannot use the skill sources in {manifest}: {error}"
        return stopped_result((unusable,), surroundings, started)
    return borrow_skills(checkout, sources, surroundings, dry_run=dry_run)
