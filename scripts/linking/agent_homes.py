"""The layout of a person's agent homes: which links linking puts there.

Linking and unlinking share these names, so that where each agent file is
linked, what its link stores, and which links of that form have gone stale are
each said in one place.
"""

from pathlib import Path

from shared.checkout import SHARED_HOME, SKILLS_FOLDER, skill_names, skills_folder
from shared.links import Link

CLAUDE_HOME = ".claude"
USER_AGENTS_SOURCE = "USER_AGENTS.md"
USER_AGENTS_LINK = "AGENTS.md"
CLAUDE_INSTRUCTIONS_LINK = "CLAUDE.md"
# The companion files, which the user agents file names by these same names.
COMPANION_FILES = (
    "CRITICAL_THINKING_PARTNER.md",
    "TYPESCRIPT.md",
    "REACT.md",
    "NEXTJS.md",
    "PYTHON.md",
)

# What a link directly inside the Claude home stores to reach the shared home.
SHARED_HOME_FROM_CLAUDE = Path("..") / SHARED_HOME
# What a link inside the Claude skills folder stores to reach a shared skill.
SHARED_SKILLS_FROM_CLAUDE_SKILLS = Path("..") / ".." / SHARED_HOME / SKILLS_FOLDER


def desired_links(checkout: Path, home: Path) -> tuple[Link, ...]:
    """List every link that linking ``checkout`` into ``home`` creates.

    The shared agent home links into the checkout. The Claude agent home links
    into the shared agent home, so only the shared links name the checkout.

    Args:
        checkout: The root folder of the primary checkout.
        home: The person's home folder.

    Returns:
        The fixed links, which include one link per companion file in each
        agent home, followed by one Claude skill link per skill.
    """
    source = checkout / SHARED_HOME
    shared = home / SHARED_HOME
    claude = home / CLAUDE_HOME
    fixed = (
        Link(shared / USER_AGENTS_LINK, source / USER_AGENTS_SOURCE),
        *(Link(shared / name, source / name) for name in COMPANION_FILES),
        Link(shared / SKILLS_FOLDER, skills_folder(checkout)),
        Link(
            claude / CLAUDE_INSTRUCTIONS_LINK,
            SHARED_HOME_FROM_CLAUDE / USER_AGENTS_LINK,
        ),
        *(
            Link(claude / name, SHARED_HOME_FROM_CLAUDE / name)
            for name in COMPANION_FILES
        ),
    )
    skills = tuple(
        Link(claude / SKILLS_FOLDER / name, SHARED_SKILLS_FROM_CLAUDE_SKILLS / name)
        for name in skill_names(checkout)
    )
    return fixed + skills


def stale_skill_links(home: Path, owned: frozenset[Path]) -> tuple[Path, ...]:
    """Find dangling Claude skill links of the form linking writes.

    A link qualifies only when it sits directly inside the Claude skills
    folder, stores ``../../.agents/skills/<name>``, and its target does not
    exist at the moment of the call. Call it before removing anything.

    Args:
        home: The person's home folder.
        owned: Destinations of the links linking would create today, which
            are handled separately and so are never reported here.

    Returns:
        The qualifying links, sorted by path.
    """
    claude_skills = home / CLAUDE_HOME / SKILLS_FOLDER
    if not claude_skills.is_dir():
        return ()
    return tuple(
        sorted(
            entry
            for entry in claude_skills.iterdir()
            if entry not in owned
            and entry.is_symlink()
            and entry.readlink().parent == SHARED_SKILLS_FROM_CLAUDE_SKILLS
            and not entry.exists()
        )
    )
