"""Link this repository's agent files into a person's agent homes.

Linking makes the user agents file, its companion file, and the skills of this
checkout appear under ``~/.agents`` and ``~/.claude`` as symbolic links, so
agent tools read them straight from the repository. Unlinking removes them.

Run it from the primary checkout, never from a linked worktree:

    uv run python scripts/link_agent_files.py [--dry-run] [--unlink] [--home PATH]

Linking only ever creates links: if anything already occupies a destination it
creates nothing, reports every conflict, and exits with status 1.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from checkout import (
    DEFAULT_CHECKOUT,
    SHARED_HOME,
    SKILLS_FOLDER,
    skill_names,
    skills_folder,
    worktree_refusal,
)
from links import Blocked, Link, LinkError, create_links, inspect_link, plan_links
from result import (
    EXIT_OK,
    EXIT_REFUSED,
    MISSING_LABEL,
    Result,
    print_result,
    refusal,
)

LINKS_SO_FAR_ARE_KEPT = (
    "The links created before it are kept, so fix the problem and run it again."
)

CLAUDE_HOME = ".claude"
USER_AGENTS_SOURCE = "USER_AGENTS.md"
USER_AGENTS_LINK = "AGENTS.md"
CLAUDE_INSTRUCTIONS_LINK = "CLAUDE.md"
COMPANION_FILE = "CRITICAL_THINKING_PARTNER.md"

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
        The fixed links followed by one Claude skill link per skill.
    """
    source = checkout / SHARED_HOME
    shared = home / SHARED_HOME
    claude = home / CLAUDE_HOME
    fixed = (
        Link(shared / USER_AGENTS_LINK, source / USER_AGENTS_SOURCE),
        Link(shared / COMPANION_FILE, source / COMPANION_FILE),
        Link(shared / SKILLS_FOLDER, skills_folder(checkout)),
        Link(
            claude / CLAUDE_INSTRUCTIONS_LINK,
            SHARED_HOME_FROM_CLAUDE / USER_AGENTS_LINK,
        ),
        Link(claude / COMPANION_FILE, SHARED_HOME_FROM_CLAUDE / COMPANION_FILE),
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


def link_agent_files(checkout: Path, home: Path, *, dry_run: bool) -> Result:
    """Create every missing link, or nothing at all if anything is in the way.

    Args:
        checkout: The root folder of the primary checkout.
        home: The person's home folder.
        dry_run: Report what would be linked without creating anything.

    Returns:
        Exit code 0 with one line per link, or exit code 1 with one line per
        missing source or conflict, in which case nothing was created. A link
        that cannot be created after all, though nothing was in its way, also
        ends the run with exit code 1; the links created before it stay.
    """
    links = desired_links(checkout, home)
    missing_sources = refusal(
        "Nothing was linked. This checkout does not hold every agent file:",
        MISSING_LABEL,
        [
            f"{link.target} is not in this checkout"
            for link in links
            if link.target.is_absolute() and not link.target.exists()
        ],
    )
    if missing_sources:
        return Result(EXIT_REFUSED, missing_sources)

    plan = plan_links(links)
    if plan.conflicts:
        return Result(EXIT_REFUSED, plan.refusal)
    if not dry_run:
        try:
            create_links(plan)
        except LinkError as error:
            return Result(EXIT_REFUSED, (f"Stopped: {error}", LINKS_SO_FAR_ARE_KEPT))
    return Result(EXIT_OK, plan.lines(dry_run=dry_run))


def unlink_agent_files(checkout: Path, home: Path, *, dry_run: bool) -> Result:
    """Remove the links linking creates, and stale Claude skill links.

    A destination is removed only when it is a link that stores exactly what
    linking would write there today. Real files, real folders, links pointing
    elsewhere, and a link that leads to the same place under another spelling,
    as one made by hand may, are left alone and reported.
    See ``stale_skill_links`` for the dangling links that are also removed.

    Args:
        checkout: The root folder of the primary checkout.
        home: The person's home folder.
        dry_run: Report what would be removed without removing anything.

    Returns:
        Exit code 0 with one line per destination and per stale link.
    """
    links = desired_links(checkout, home)
    inspections = tuple(inspect_link(link) for link in links)
    stale = tuple(
        (path, path.readlink())
        for path in stale_skill_links(
            home, frozenset(link.destination for link in links)
        )
    )

    verb = "would unlink" if dry_run else "unlinked"
    lines: list[str] = []
    for inspection in inspections:
        destination = inspection.link.destination
        if isinstance(inspection, Blocked):
            lines.append(f"left alone: {inspection.blocker}")
            continue
        if not inspection.in_place:
            lines.append(f"not linked: {destination}")
            continue
        # The text of the link is compared, not a path made from it: a path
        # drops a trailing slash and spare steps, which linking never writes.
        stored = os.readlink(destination)
        if stored != os.fspath(inspection.link.target):
            lines.append(
                f"left alone: {destination} is a link to {stored}, which is not "
                "how linking writes it"
            )
            continue
        if not dry_run:
            destination.unlink()
        lines.append(f"{verb}: {destination}")
    for path, stored in stale:
        if not dry_run:
            path.unlink()
        lines.append(f"{verb} stale link: {path} -> {stored}")
    return Result(EXIT_OK, tuple(lines))


def run(
    checkout: Path, home: Path, *, unlink: bool = False, dry_run: bool = False
) -> Result:
    """Link or unlink the agent files of ``checkout`` under ``home``.

    Args:
        checkout: The root folder of the checkout the script belongs to.
        home: The person's home folder.
        unlink: Remove the links instead of creating them.
        dry_run: Report what would change without changing anything.

    Returns:
        The exit code and the lines to report. Running from a linked worktree
        is refused in every mode, because its links would break once the
        worktree is removed.
    """
    wrong_checkout = worktree_refusal(checkout)
    if wrong_checkout:
        return Result(EXIT_REFUSED, wrong_checkout)
    if unlink:
        return unlink_agent_files(checkout, home, dry_run=dry_run)
    return link_agent_files(checkout, home, dry_run=dry_run)


def _parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the command-line options."""
    parser = argparse.ArgumentParser(
        description="Link this repository's agent files into your agent homes."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show what would change without changing anything",
    )
    parser.add_argument(
        "--unlink",
        action="store_true",
        help="remove the links, and dangling Claude skill links of the same form",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=None,
        metavar="PATH",
        help="use PATH as the home folder (default: your own home folder)",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None, *, checkout: Path = DEFAULT_CHECKOUT
) -> int:
    """Run the script from the command line.

    Args:
        argv: The command-line arguments, or ``None`` to read ``sys.argv``.
        checkout: The checkout to link from; the one holding this script.

    Returns:
        The process exit code: 0 on success, 1 when the run was refused.
    """
    arguments = _parse_arguments(argv)
    home = Path.home() if arguments.home is None else arguments.home
    return print_result(
        run(
            checkout,
            home.expanduser().absolute(),
            unlink=arguments.unlink,
            dry_run=arguments.dry_run,
        )
    )


if __name__ == "__main__":
    sys.exit(main())
