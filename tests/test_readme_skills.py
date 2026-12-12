"""Tests that the README's Skills section matches the skills in this repository."""

import re

from link_agent_files import DEFAULT_CHECKOUT, skill_names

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


def test_every_skill_in_the_repository_is_listed_in_the_readme() -> None:
    unlisted = set(skill_names(DEFAULT_CHECKOUT)) - listed_skills()

    assert not unlisted, f"add a Skills row to README.md for: {sorted(unlisted)}"


def test_readme_lists_no_skill_that_is_not_in_the_repository() -> None:
    stale = listed_skills() - set(skill_names(DEFAULT_CHECKOUT))

    assert not stale, f"remove the Skills row from README.md for: {sorted(stale)}"
