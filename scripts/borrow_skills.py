"""Borrow third-party skills: clone their skill sources and link them in.

Borrowing reads the skill sources listed in ``scripts/third-party-skills.json``,
clones each one this machine does not have yet, and makes its skills appear in
this checkout's skills folder as symbolic links that git ignores. Nothing is
copied, and a checkout that already exists is never pulled or changed.

Run it from the primary checkout, never from a linked worktree:

    uv run python scripts/borrow_skills.py [--dry-run]

Borrowing only ever clones and creates links: if anything already occupies a
checkout's folder or a link's path it reports every conflict, creates no link,
and exits with status 1.
"""

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Protocol

from link_agent_files import (
    DEFAULT_CHECKOUT,
    EXIT_OK,
    EXIT_REFUSED,
    GIT_ENTRY,
    SHARED_HOME,
    SKILL_FILE,
    SKILLS_FOLDER,
    Link,
    LinkState,
    inspect_link,
    primary_checkout_for,
)

DEFAULT_MANIFEST = DEFAULT_CHECKOUT / "scripts" / "third-party-skills.json"
MANIFEST_FIELDS = frozenset(
    {"name", "description", "repository", "branch", "checkout", "skills", "except"}
)
HOME_PREFIX = "~/"
ANY_FOLDER = "*"

DISABLED_SKILL_FILE = "SKILL_DISABLED.md"
# A disabled skill is still borrowed, so that enabling it later needs no new link.
SKILL_FILES = (SKILL_FILE, DISABLED_SKILL_FILE)

IGNORE_FILE = ".gitignore"
IGNORED_SKILLS_PREFIX = f"{SHARED_HOME}/{SKILLS_FOLDER}/"
IGNORE_HEADER = (
    "# Locally symlinked third-party skills (no trailing slash: a symlink is not a",
    "# directory to git, so a `dir/` pattern would not match it)",
)

LINK_AGENT_FILES_COMMAND = "uv run python scripts/link_agent_files.py"

type Clock = Callable[[], float]
type Report = Callable[[str], None]


class ManifestError(ValueError):
    """The list of skill sources cannot be used as written."""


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


@dataclass(frozen=True)
class SkillSource:
    """A third-party repository, and which of its folders are skills to borrow.

    Attributes:
        name: The label the skill source is reported under.
        repository: The URL its checkout is cloned from.
        branch: The branch to check out.
        checkout: The folder its clone lives in.
        skills: Paths inside the checkout: a skill folder, or ``folder/*``.
        excluded: Names of skill folders to leave out of what ``skills`` matches.
    """

    name: str
    repository: str
    branch: str
    checkout: Path
    skills: tuple[str, ...]
    excluded: tuple[str, ...] = ()


class CheckoutState(Enum):
    """What currently occupies a skill source's checkout folder."""

    MISSING = "missing"
    CLONED = "cloned"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class CheckoutInspection:
    """The state of one skill source's checkout, with the blocker if any."""

    source: SkillSource
    state: CheckoutState
    blocker: str = ""


@dataclass(frozen=True)
class SkillFolders:
    """What a skill source's entries found in its checkout.

    Attributes:
        folders: The skill folders to borrow.
        left_out: The skill folders found but excluded by the skill source.
        problems: One line for each skills entry that found no skill folder.
    """

    folders: tuple[Path, ...]
    left_out: tuple[Path, ...]
    problems: tuple[str, ...]


def _required_text(entry: Mapping[str, object], field: str, where: str) -> str:
    """Read a field of a manifest entry that must be a non-empty string."""
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ManifestError(f"{where}: {field!r} must be a non-empty string")
    return value


def _checkout_path(written: str, home: Path, where: str) -> Path:
    """Turn a manifest entry's checkout into an absolute path under ``home``."""
    if written.startswith(HOME_PREFIX):
        return home / written.removeprefix(HOME_PREFIX)
    path = Path(written)
    if not path.is_absolute():
        raise ManifestError(
            f"{where}: 'checkout' must be an absolute path or start with "
            f"{HOME_PREFIX!r}, not {written!r}"
        )
    return path


def _is_pattern(skills_entry: str) -> bool:
    """Tell whether a skills entry names every folder inside another folder."""
    return PurePosixPath(skills_entry).name == ANY_FOLDER


def _skills_entry(written: object, where: str) -> str:
    """Check one skills entry: a folder inside the checkout, or ``folder/*``."""
    if not isinstance(written, str):
        raise ManifestError(f"{where}: {written!r} is not a path inside the checkout")
    path = PurePosixPath(written)
    if not path.parts or path.is_absolute() or ".." in path.parts:
        raise ManifestError(f"{where}: {written!r} is not a path inside the checkout")
    starred = [part for part in path.parts if ANY_FOLDER in part]
    if starred and (starred != [ANY_FOLDER] or not _is_pattern(written)):
        raise ManifestError(f"{where}: {written!r} may only end in '/{ANY_FOLDER}'")
    return written


def _excluded_names(written: object, where: str) -> tuple[str, ...]:
    """Check a manifest entry's exceptions: a list of skill folder names."""
    if not isinstance(written, list) or not all(
        isinstance(name, str)
        and PurePosixPath(name).parts == (name,)
        and ANY_FOLDER not in name
        for name in written
    ):
        raise ManifestError(
            f"{where}: 'except' must be a list of skill folder names, not {written!r}"
        )
    return tuple(written)


def _skill_source(entry: object, position: int, home: Path) -> SkillSource:
    """Check one manifest entry and turn it into a skill source."""
    where = f"entry {position}"
    if not isinstance(entry, dict):
        raise ManifestError(f"{where} must be an object")
    unknown = sorted(set(entry) - MANIFEST_FIELDS)
    if unknown:
        raise ManifestError(
            f"{where} has an unknown field {unknown[0]!r}; "
            f"the fields are {', '.join(sorted(MANIFEST_FIELDS))}"
        )
    if not isinstance(entry.get("description", ""), str):
        raise ManifestError(f"{where}: 'description' must be a string")
    skills = entry.get("skills")
    if not isinstance(skills, list) or not skills:
        raise ManifestError(f"{where}: 'skills' must be a non-empty list of paths")
    return SkillSource(
        name=_required_text(entry, "name", where),
        repository=_required_text(entry, "repository", where),
        branch=_required_text(entry, "branch", where),
        checkout=_checkout_path(_required_text(entry, "checkout", where), home, where),
        skills=tuple(_skills_entry(written, where) for written in skills),
        excluded=_excluded_names(entry.get("except", []), where),
    )


def parse_manifest(text: str, home: Path) -> tuple[SkillSource, ...]:
    """Read the skill sources out of the text of a manifest.

    Args:
        text: The manifest: a JSON list with one object per skill source.
        home: The person's home folder, which a leading ``~/`` in a checkout
            stands for.

    Returns:
        The skill sources, in the order the manifest lists them.

    Raises:
        ManifestError: If the text is not JSON, or an entry has an unknown,
            missing, or malformed field, or two entries share a name.
    """
    try:
        entries = json.loads(text)
    except json.JSONDecodeError as error:
        raise ManifestError(f"it is not valid JSON: {error}") from error
    if not isinstance(entries, list):
        raise ManifestError("it must be a list of skill sources")
    sources = tuple(
        _skill_source(entry, position, home)
        for position, entry in enumerate(entries, start=1)
    )
    names = [source.name for source in sources]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ManifestError(
            "more than one skill source is named "
            + ", ".join(repr(name) for name in repeated)
        )
    return sources


def inspect_checkout(source: SkillSource, git: Git) -> CheckoutInspection:
    """Report whether a skill source's checkout is missing, cloned, or blocked."""
    checkout = source.checkout
    if not checkout.exists() and not checkout.is_symlink():
        return CheckoutInspection(source, CheckoutState.MISSING)
    if not checkout.is_dir():
        return CheckoutInspection(
            source, CheckoutState.BLOCKED, f"{checkout} is not a folder"
        )
    origin = git.origin_of(checkout)
    if origin is None:
        return CheckoutInspection(
            source,
            CheckoutState.BLOCKED,
            f"{checkout} is not a checkout of {source.repository}",
        )
    if origin != source.repository:
        return CheckoutInspection(
            source,
            CheckoutState.BLOCKED,
            f"{checkout} is a checkout of {origin}, not {source.repository}",
        )
    return CheckoutInspection(source, CheckoutState.CLONED)


def _holds_skill(folder: Path) -> bool:
    """Tell whether ``folder`` holds a skill file, enabled or disabled."""
    return any((folder / name).is_file() for name in SKILL_FILES)


def _matching_folders(source: SkillSource, skills_entry: str) -> tuple[Path, ...]:
    """List the skill folders one skills entry names in a cloned checkout."""
    path = source.checkout / skills_entry
    if not _is_pattern(skills_entry):
        return (path,) if _holds_skill(path) else ()
    if not path.parent.is_dir():
        return ()
    return tuple(
        sorted(child for child in path.parent.iterdir() if _holds_skill(child))
    )


def skill_folders(source: SkillSource) -> SkillFolders:
    """Find the skill folders a cloned skill source offers.

    Args:
        source: A skill source whose checkout exists.

    Returns:
        Every folder its skills entries name that holds a skill file, split
        into those to borrow and those the skill source leaves out, and one
        problem line for each entry that names no such folder.
    """
    matched: list[Path] = []
    problems: list[str] = []
    for skills_entry in source.skills:
        matches = _matching_folders(source, skills_entry)
        matched.extend(matches)
        if not matches:
            problems.append(
                f"missing: {source.name} has no skill folder matching "
                f"{skills_entry!r} in {source.checkout}"
            )
    # Two entries can name one folder; it is still one skill.
    distinct = tuple(dict.fromkeys(matched))
    return SkillFolders(
        folders=tuple(f for f in distinct if f.name not in source.excluded),
        left_out=tuple(f for f in distinct if f.name in source.excluded),
        problems=tuple(problems),
    )


def desired_links(checkout: Path, folders: Sequence[Path]) -> tuple[Link, ...]:
    """List the link each skill folder gets in the skills folder of ``checkout``."""
    skills = checkout / SHARED_HOME / SKILLS_FOLDER
    return tuple(
        dict.fromkeys(Link(skills / folder.name, folder) for folder in folders)
    )


def _name_clashes(links: Sequence[Link]) -> tuple[str, ...]:
    """Describe every skill name that two different skill folders would take."""
    targets: dict[Path, list[Path]] = {}
    for link in links:
        targets.setdefault(link.destination, []).append(link.target)
    return tuple(
        f"{destination} cannot link to both "
        + " and ".join(str(target) for target in clashing)
        for destination, clashing in targets.items()
        if len(clashing) > 1
    )


def _missing_patterns(text: str, patterns: Sequence[str]) -> tuple[str, ...]:
    """List the patterns that the text of an ignore file does not hold yet."""
    present = {line.strip() for line in text.splitlines()}
    return tuple(
        pattern for pattern in dict.fromkeys(patterns) if pattern not in present
    )


def ignore_text_with(text: str, patterns: Sequence[str]) -> str:
    """Add ignore patterns for borrowed skills to the text of an ignore file.

    Args:
        text: The current text of the ignore file; empty if there is none.
        patterns: The patterns it must hold, one per borrowed skill.

    Returns:
        The text with each missing pattern added after the last borrowed skill
        it already ignores, or in a new commented block at the end when it
        ignores none. Text that already holds every pattern is returned as is.
    """
    missing = _missing_patterns(text, patterns)
    if not missing:
        return text
    lines = text.splitlines()
    borrowed = [
        index
        for index, line in enumerate(lines)
        if line.startswith(IGNORED_SKILLS_PREFIX)
    ]
    if borrowed:
        block_end = borrowed[-1] + 1
        updated = [*lines[:block_end], *missing, *lines[block_end:]]
    else:
        separator = [""] if lines and lines[-1].strip() else []
        updated = [*lines, *separator, *IGNORE_HEADER, *missing]
    return "\n".join(updated) + "\n"


def _elapsed(seconds: float) -> str:
    """Format a duration for a report line."""
    return f"{seconds:.1f}s"


def _count(number: int, noun: str) -> str:
    """Format a count with its noun, plural unless there is exactly one."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _refuse(report: Report, heading: str, lines: Sequence[str]) -> int:
    """Report why a run changes nothing more, and give the refusal exit code."""
    report(heading)
    for line in dict.fromkeys(lines):
        report(line)
    return EXIT_REFUSED


def _clone_missing(
    inspections: Sequence[CheckoutInspection],
    git: Git,
    *,
    dry_run: bool,
    clock: Clock,
    report: Report,
) -> bool:
    """Clone every missing checkout, reporting one numbered step per source.

    Returns:
        ``False`` as soon as one clone fails, ``True`` otherwise.
    """
    for position, inspection in enumerate(inspections, start=1):
        source = inspection.source
        step = f"[{position}/{len(inspections)}] {source.name}"
        if inspection.state is CheckoutState.CLONED:
            report(f"{step}: already cloned at {source.checkout}")
            continue
        where = f"{source.repository} into {source.checkout}"
        if dry_run:
            report(f"{step}: would clone {where}")
            continue
        report(f"{step}: cloning {where}")
        started = clock()
        try:
            git.clone(source.repository, source.branch, source.checkout)
        except CloneError as error:
            took = _elapsed(clock() - started)
            report(f"{step}: clone failed after {took}: {error}")
            return False
        report(f"{step}: cloned in {_elapsed(clock() - started)}")
    return True


def _link_skills(links: Sequence[Link], *, dry_run: bool, report: Report) -> None:
    """Create each link that is not in place, reporting the paths of every one."""
    verb = "would link" if dry_run else "linked"
    for link in links:
        if inspect_link(link).state is LinkState.LINKED:
            report(f"already linked: {link.destination} -> {link.target}")
            continue
        if not dry_run:
            link.destination.parent.mkdir(parents=True, exist_ok=True)
            link.destination.symlink_to(link.target)
        report(f"{verb}: {link.destination} -> {link.target}")


def _ignore_skills(
    checkout: Path, links: Sequence[Link], *, dry_run: bool, report: Report
) -> None:
    """Make git ignore each link, reporting every pattern that had to be added."""
    ignore_file = checkout / IGNORE_FILE
    text = ignore_file.read_text(encoding="utf-8") if ignore_file.is_file() else ""
    patterns = [f"{IGNORED_SKILLS_PREFIX}{link.destination.name}" for link in links]
    missing = _missing_patterns(text, patterns)
    if missing and not dry_run:
        ignore_file.write_text(ignore_text_with(text, patterns), encoding="utf-8")
    verb = "would ignore" if dry_run else "ignored"
    for pattern in missing:
        report(f"{verb}: {pattern} in {ignore_file}")


def borrow_skills(
    checkout: Path,
    sources: Sequence[SkillSource],
    git: Git,
    *,
    dry_run: bool,
    clock: Clock,
    report: Report,
) -> int:
    """Clone each missing skill source, then link every skill into ``checkout``.

    Checkout conflicts are found before anything is cloned. Link conflicts can
    only be found once every checkout exists, and are found before any link is
    created, so a run either creates every missing link or none.

    Args:
        checkout: The root folder of the primary checkout.
        sources: The skill sources to borrow from.
        git: What clones a repository and names a checkout's origin.
        dry_run: Report what would change without changing anything.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each line of progress as soon as it is known.

    Returns:
        Exit code 0 when every skill is linked and ignored, or 1 when a
        conflict, a missing skill, or a failed clone stopped the run.
    """
    started = clock()
    inspections = tuple(inspect_checkout(source, git) for source in sources)
    blocked = tuple(
        f"conflict: {inspection.blocker}"
        for inspection in inspections
        if inspection.state is CheckoutState.BLOCKED
    )
    if blocked:
        return _refuse(
            report,
            "Nothing was cloned or linked. Move these out of the way and run it again:",
            blocked,
        )
    if not _clone_missing(
        inspections, git, dry_run=dry_run, clock=clock, report=report
    ):
        return _refuse(
            report,
            "Nothing was linked. Checkouts already cloned are kept, so fix the "
            "problem and run it again.",
            (),
        )

    # A dry run clones nothing, so a missing checkout's skills are still unknown.
    uncloned = tuple(
        inspection.source
        for inspection in inspections
        if dry_run and inspection.state is CheckoutState.MISSING
    )
    cloned = tuple(source for source in sources if source not in uncloned)
    found = tuple(skill_folders(source) for source in cloned)
    problems = tuple(problem for folders in found for problem in folders.problems)
    if problems:
        return _refuse(
            report,
            "Nothing was linked. These skills are not in their checkouts:",
            problems,
        )
    links = desired_links(
        checkout, tuple(folder for folders in found for folder in folders.folders)
    )
    conflicts = _name_clashes(links) + tuple(
        inspection.blocker
        for inspection in map(inspect_link, links)
        if inspection.state is LinkState.BLOCKED
    )
    if conflicts:
        return _refuse(
            report,
            "Nothing was linked. Move these out of the way and run it again:",
            tuple(f"conflict: {conflict}" for conflict in conflicts),
        )

    _link_skills(links, dry_run=dry_run, report=report)
    for source, folders in zip(cloned, found, strict=True):
        for folder in folders.left_out:
            report(f"left out: {folder} (an exception of {source.name})")
    for source in uncloned:
        for skills_entry in source.skills:
            report(f"would link: {skills_entry!r} from {source.checkout} once cloned")
    _ignore_skills(checkout, links, dry_run=dry_run, report=report)

    took = _elapsed(clock() - started)
    if dry_run:
        report(f"Dry run finished in {took}: nothing was changed.")
        return EXIT_OK
    report(
        f"Borrowed {_count(len(links), 'skill')} from "
        f"{_count(len(sources), 'skill source')} in {took}."
    )
    report(f"Run `{LINK_AGENT_FILES_COMMAND}` to link them into your agent homes.")
    return EXIT_OK


def run(
    checkout: Path,
    home: Path,
    manifest: Path,
    git: Git,
    *,
    clock: Clock,
    report: Report,
    dry_run: bool = False,
) -> int:
    """Borrow the skills of every skill source listed in a manifest file.

    Args:
        checkout: The root folder of the checkout the script belongs to.
        home: The person's home folder.
        manifest: The file listing the skill sources.
        git: What clones a repository and names a checkout's origin.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each line of progress as soon as it is known.
        dry_run: Report what would change without changing anything.

    Returns:
        The exit code. Running from a linked worktree is refused, because the
        links would be created where no agent home looks and would vanish with
        the worktree. A manifest that cannot be read or used is refused too.
    """
    primary_checkout = primary_checkout_for(checkout)
    if primary_checkout is not None:
        return _refuse(
            report,
            f"Refusing to run from a linked worktree: {checkout}",
            (f"Run it from the primary checkout instead: {primary_checkout}",),
        )
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError as error:
        return _refuse(
            report, f"Cannot read the skill sources in {manifest}: {error}", ()
        )
    try:
        sources = parse_manifest(text, home)
    except ManifestError as error:
        return _refuse(
            report, f"Cannot use the skill sources in {manifest}: {error}", ()
        )
    return borrow_skills(
        checkout, sources, git, dry_run=dry_run, clock=clock, report=report
    )


class SubprocessGit:
    """Git run as a subprocess, with its own progress meter left on screen."""

    def origin_of(self, checkout: Path) -> str | None:
        """Return the repository ``checkout`` was cloned from.

        Args:
            checkout: The folder to ask about.

        Returns:
            The URL of its ``origin`` remote, or ``None`` when the folder is
            not the root of a checkout or has no such remote.
        """
        # Without this, git would answer for whatever checkout encloses the folder.
        if not (checkout / GIT_ENTRY).exists():
            return None
        completed = subprocess.run(
            ["git", "-C", str(checkout), "remote", "get-url", "origin"],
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


def _print_now(line: str) -> None:
    """Print a line at once, so it stays in order with git's progress meter."""
    print(line, flush=True)


def _parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """Parse the command-line options."""
    parser = argparse.ArgumentParser(
        description="Clone third-party skill sources and link their skills in."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show what would change without changing anything",
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None, *, checkout: Path = DEFAULT_CHECKOUT
) -> int:
    """Run the script from the command line.

    Args:
        argv: The command-line arguments, or ``None`` to read ``sys.argv``.
        checkout: The checkout to borrow into; the one holding this script.

    Returns:
        The process exit code: 0 on success, 1 when the run was refused.
    """
    arguments = _parse_arguments(argv)
    return run(
        checkout,
        Path.home(),
        DEFAULT_MANIFEST,
        SubprocessGit(),
        clock=time.monotonic,
        report=_print_now,
        dry_run=arguments.dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
