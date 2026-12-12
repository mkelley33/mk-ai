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
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

DEFAULT_CHECKOUT = Path(__file__).resolve().parents[1]

SHARED_HOME = ".agents"
CLAUDE_HOME = ".claude"
SKILLS_FOLDER = "skills"
SKILL_FILE = "SKILL.md"
USER_AGENTS_SOURCE = "USER_AGENTS.md"
USER_AGENTS_LINK = "AGENTS.md"
CLAUDE_INSTRUCTIONS_LINK = "CLAUDE.md"
COMPANION_FILE = "CRITICAL_THINKING_PARTNER.md"

# What a link directly inside the Claude home stores to reach the shared home.
SHARED_HOME_FROM_CLAUDE = Path("..") / SHARED_HOME
# What a link inside the Claude skills folder stores to reach a shared skill.
SHARED_SKILLS_FROM_CLAUDE_SKILLS = Path("..") / ".." / SHARED_HOME / SKILLS_FOLDER

GIT_ENTRY = ".git"
GIT_DIR_PREFIX = "gitdir:"
GIT_WORKTREES_FOLDER = "worktrees"

EXIT_OK = 0
EXIT_REFUSED = 1


@dataclass(frozen=True)
class Link:
    """A symbolic link to create: where it lives and what it stores."""

    destination: Path
    target: Path


class LinkState(Enum):
    """What currently occupies a link's destination."""

    MISSING = "missing"
    LINKED = "linked"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class Inspection:
    """The state of one link's destination, with the blocker if there is one."""

    link: Link
    state: LinkState
    blocker: str = ""


@dataclass(frozen=True)
class Result:
    """The outcome of one run: an exit code and the lines to report."""

    exit_code: int
    lines: tuple[str, ...]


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


def skill_names(checkout: Path) -> tuple[str, ...]:
    """List the skills in ``checkout``: folders that hold a skill file."""
    skills = checkout / SHARED_HOME / SKILLS_FOLDER
    if not skills.is_dir():
        return ()
    return tuple(
        sorted(
            folder.name
            for folder in skills.iterdir()
            if (folder / SKILL_FILE).is_file()
        )
    )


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
        Link(shared / SKILLS_FOLDER, source / SKILLS_FOLDER),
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


def _blocking_ancestor(destination: Path) -> Path | None:
    """Find the nearest existing ancestor if it cannot hold ``destination``."""
    for ancestor in destination.parents:
        if ancestor.is_symlink() or ancestor.exists():
            return None if ancestor.is_dir() else ancestor
    return None


def inspect_link(link: Link) -> Inspection:
    """Report whether ``link`` is missing, already in place, or blocked."""
    destination = link.destination
    ancestor = _blocking_ancestor(destination)
    if ancestor is not None:
        return Inspection(link, LinkState.BLOCKED, f"{ancestor} is not a directory")
    if destination.is_symlink():
        stored = destination.readlink()
        if stored == link.target:
            return Inspection(link, LinkState.LINKED)
        return Inspection(
            link, LinkState.BLOCKED, f"{destination} is a link to {stored}"
        )
    if destination.is_dir():
        return Inspection(link, LinkState.BLOCKED, f"{destination} is a directory")
    if destination.exists():
        return Inspection(link, LinkState.BLOCKED, f"{destination} is a file")
    return Inspection(link, LinkState.MISSING)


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


def _create(link: Link) -> None:
    """Create ``link``, along with any missing folders above it."""
    link.destination.parent.mkdir(parents=True, exist_ok=True)
    link.destination.symlink_to(link.target)


def link_agent_files(checkout: Path, home: Path, *, dry_run: bool) -> Result:
    """Create every missing link, or nothing at all if anything is in the way.

    Args:
        checkout: The root folder of the primary checkout.
        home: The person's home folder.
        dry_run: Report what would be linked without creating anything.

    Returns:
        Exit code 0 with one line per link, or exit code 1 with one line per
        missing source or conflict, in which case nothing was created.
    """
    links = desired_links(checkout, home)
    missing_sources = tuple(
        link.target
        for link in links
        if link.target.is_absolute() and not link.target.exists()
    )
    if missing_sources:
        return Result(
            EXIT_REFUSED,
            (
                "Nothing was linked. This checkout does not hold every agent file:",
                *(
                    f"missing: {path} is not in this checkout"
                    for path in missing_sources
                ),
            ),
        )

    inspections = tuple(inspect_link(link) for link in links)
    conflicts = tuple(
        inspection.blocker
        for inspection in inspections
        if inspection.state is LinkState.BLOCKED
    )
    if conflicts:
        return Result(
            EXIT_REFUSED,
            (
                "Nothing was linked. Move these out of the way and run it again:",
                *dict.fromkeys(f"conflict: {blocker}" for blocker in conflicts),
            ),
        )

    verb = "would link" if dry_run else "linked"
    lines: list[str] = []
    for inspection in inspections:
        link = inspection.link
        if inspection.state is LinkState.LINKED:
            lines.append(f"already linked: {link.destination} -> {link.target}")
            continue
        if not dry_run:
            _create(link)
        lines.append(f"{verb}: {link.destination} -> {link.target}")
    return Result(EXIT_OK, tuple(lines))


def unlink_agent_files(checkout: Path, home: Path, *, dry_run: bool) -> Result:
    """Remove the links linking creates, and stale Claude skill links.

    A destination is removed only when it is a link storing exactly what
    linking would store today. Real files, real folders, and links pointing
    elsewhere are left alone and reported. See ``stale_skill_links`` for the
    dangling links that are also removed.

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
        if inspection.state is LinkState.MISSING:
            lines.append(f"not linked: {destination}")
            continue
        if inspection.state is LinkState.BLOCKED:
            lines.append(f"left alone: {inspection.blocker}")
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
    primary_checkout = primary_checkout_for(checkout)
    if primary_checkout is not None:
        return Result(
            EXIT_REFUSED,
            (
                f"Refusing to run from a linked worktree: {checkout}",
                f"Run it from the primary checkout instead: {primary_checkout}",
            ),
        )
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
    result = run(
        checkout,
        home.expanduser().absolute(),
        unlink=arguments.unlink,
        dry_run=arguments.dry_run,
    )
    stream = sys.stdout if result.exit_code == EXIT_OK else sys.stderr
    for line in result.lines:
        print(line, file=stream)
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
