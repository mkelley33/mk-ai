"""Tests that the README's Skills section matches the skills in this repository."""

import re
from pathlib import Path

from link_agent_files import (
    DEFAULT_CHECKOUT,
    SHARED_HOME,
    SKILL_FILE,
    SKILLS_FOLDER,
    skill_names,
)

README = DEFAULT_CHECKOUT / "README.md"
SKILLS_HEADING = "## Skills"
NEXT_SECTION = "\n## "
# A row of the Skills table: its first cell is the skill's slash command.
SKILL_ROW = re.compile(r"^\| `/(?P<name>[^`\s]+)`", re.MULTILINE)


def skills_section(readme: str) -> str:
    """Return the body of the README's Skills section, up to the next section."""
    _, heading, rest = readme.partition(f"\n{SKILLS_HEADING}\n")
    assert heading, f"README.md has no '{SKILLS_HEADING}' section"
    return rest.partition(NEXT_SECTION)[0]


def listed_skills() -> set[str]:
    """Collect the skill names the README's Skills section has a row for."""
    section = skills_section(README.read_text())
    return {match["name"] for match in SKILL_ROW.finditer(section)}


def repository_skill_names(checkout: Path) -> set[str]:
    """Collect the skills ``checkout`` itself holds, skipping symlinked ones.

    A symlinked skill folder points at a skill kept outside the repository (a
    local, gitignored install), so the README does not document it.
    """
    skills = checkout / SHARED_HOME / SKILLS_FOLDER
    return {name for name in skill_names(checkout) if not (skills / name).is_symlink()}


def add_skill(folder: Path) -> None:
    """Create ``folder`` as a skill folder holding a skill file."""
    folder.mkdir(parents=True)
    (folder / SKILL_FILE).write_text("# skill\n")


def test_every_skill_in_the_repository_is_listed_in_the_readme() -> None:
    unlisted = repository_skill_names(DEFAULT_CHECKOUT) - listed_skills()

    assert not unlisted, f"add a Skills row to README.md for: {sorted(unlisted)}"


def test_readme_lists_no_skill_that_is_not_in_the_repository() -> None:
    stale = listed_skills() - repository_skill_names(DEFAULT_CHECKOUT)

    assert not stale, f"remove the Skills row from README.md for: {sorted(stale)}"


def test_symlinked_skill_is_not_counted_as_a_repository_skill(tmp_path: Path) -> None:
    checkout = tmp_path / "checkout"
    add_skill(checkout / SHARED_HOME / SKILLS_FOLDER / "mk-pr")
    outside = tmp_path / "elsewhere" / "third-party"
    add_skill(outside)
    (checkout / SHARED_HOME / SKILLS_FOLDER / "third-party").symlink_to(outside)

    assert repository_skill_names(checkout) == {"mk-pr"}
