"""The layout of a checkout of this repository, and which checkout is primary.

The commands that link files out of a checkout or into it share these names, so
that where the skills live, what makes a folder a skill or a disabled skill,
and which checkout is the primary one are each said in one place.
"""

from pathlib import Path

# The checkout this file is in: above its package and the scripts folder.
DEFAULT_CHECKOUT = Path(__file__).resolve().parents[2]

SHARED_HOME = ".agents"
SKILLS_FOLDER = "skills"
# Where a checkout keeps its skills, from its root.
SKILLS_PATH = Path(SHARED_HOME) / SKILLS_FOLDER
SKILL_FILE = "SKILL.md"
# Disabling a skill renames its skill file to this, so agents stop finding it.
DISABLED_SKILL_FILE = "SKILL_DISABLED.md"

GIT_ENTRY = ".git"
GIT_DIR_PREFIX = "gitdir:"
GIT_WORKTREES_FOLDER = "worktrees"


def primary_checkout_for(checkout: Path) -> Path | None:
    """Find the primary checkout that ``checkout`` is a linked worktree of.

    Args:
        checkout: The root folder of a checkout of this repository.

    Returns:
        The primary checkout's root, or ``None`` when ``checkout`` is not a
        linked worktree (it is the primary checkout, or has no git data).
    """
    git_entry = checkout / GIT_ENTRY
    if not git_entry.is_file():
        return None
    for line in git_entry.read_text(encoding="utf-8").splitlines():
        if not line.startswith(GIT_DIR_PREFIX):
            continue
        git_dir = (checkout / line.removeprefix(GIT_DIR_PREFIX).strip()).resolve()
        if git_dir.parent.name == GIT_WORKTREES_FOLDER:
            return git_dir.parent.parent.parent
    return None


def worktree_refusal(checkout: Path) -> tuple[str, ...]:
    """Say why a command will not run from ``checkout``, if it must not.

    A link into a linked worktree breaks once the worktree is removed, and a
    link created inside one is where no agent home looks.

    Args:
        checkout: The root folder of the checkout the command is run from.

    Returns:
        The lines to report, or none when ``checkout`` is a primary checkout.
    """
    primary_checkout = primary_checkout_for(checkout)
    if primary_checkout is None:
        return ()
    return (
        f"Refusing to run from a linked worktree: {checkout}",
        f"Run it from the primary checkout instead: {primary_checkout}",
    )


def holds_skill(folder: Path) -> bool:
    """Tell whether ``folder`` is a skill: a folder that holds a skill file."""
    return (folder / SKILL_FILE).is_file()


def holds_disabled_skill(folder: Path) -> bool:
    """Tell whether ``folder`` is a skill that has been disabled."""
    return (folder / DISABLED_SKILL_FILE).is_file()


def skills_folder(checkout: Path) -> Path:
    """Give the folder in which ``checkout`` keeps its skills."""
    return checkout / SKILLS_PATH


def skill_names(checkout: Path) -> tuple[str, ...]:
    """List the skills in ``checkout``, leaving out the disabled ones."""
    skills = skills_folder(checkout)
    if not skills.is_dir():
        return ()
    return tuple(
        sorted(folder.name for folder in skills.iterdir() if holds_skill(folder))
    )
