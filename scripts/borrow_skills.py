"""Borrow third-party skills: clone their skill sources and link them in.

Borrowing reads the skill sources listed in ``scripts/third-party-skills.json``,
clones each one this machine does not have yet, and makes its skills appear in
this checkout's skills folder as symbolic links that git ignores. Nothing is
copied, and a checkout that already exists is never pulled or changed.

Run it from the primary checkout, never from a linked worktree:

    uv run python scripts/borrow_skills.py [--dry-run] [--home PATH]

Borrowing only ever clones and creates links: if anything already occupies a
checkout's folder or a link's path it reports every conflict on the error
stream, creates no link, and exits with status 1.
"""

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol, Self

from checkout import (
    DEFAULT_CHECKOUT,
    GIT_ENTRY,
    SHARED_HOME,
    SKILLS_FOLDER,
    holds_disabled_skill,
    holds_skill,
    worktree_refusal,
)
from links import Link, LinkPlan, create_links, plan_links
from result import (
    CONFLICT_LABEL,
    EXIT_OK,
    EXIT_REFUSED,
    MISSING_LABEL,
    Result,
    print_result,
    refusal,
)

# Where a checkout keeps its list of skill sources.
MANIFEST = Path("scripts") / "third-party-skills.json"
DEFAULT_MANIFEST = DEFAULT_CHECKOUT / MANIFEST
MANIFEST_FIELDS = frozenset(
    {"name", "description", "repository", "branch", "checkout", "skills", "except"}
)
HOME_PREFIX = "~/"
ANY_FOLDER = "*"

IGNORE_FILE = ".gitignore"
NEGATION = "!"
IGNORED_SKILLS_PREFIX = f"{SHARED_HOME}/{SKILLS_FOLDER}/"
IGNORE_TITLE = "# Locally symlinked third-party skills"
IGNORE_HEADER = (
    f"{IGNORE_TITLE} (no trailing slash: a symlink is not a",
    "# directory to git, so a `dir/` pattern would not match it)",
)

LINK_AGENT_FILES_COMMAND = "uv run python scripts/link_agent_files.py"

type Clock = Callable[[], float]
type Report = Callable[[str], None]


class ManifestError(ValueError):
    """The list of skill sources cannot be used as written."""


class CloneError(RuntimeError):
    """A repository could not be cloned."""


class IgnoreFileError(RuntimeError):
    """The ignore file cannot be read, written, or made to ignore a link."""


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
class SkillsEntry:
    """One entry of a skill source's skills: a skill folder, or all in a folder.

    Attributes:
        written: The skills entry as the manifest wrote it, used in reports.
        folder: A path inside the checkout: the skill folder itself, or the
            folder whose skill folders are meant.
        every_folder_inside: Whether it stands for each skill folder
            directly inside ``folder``, not for ``folder`` itself.
    """

    written: str
    folder: PurePosixPath
    every_folder_inside: bool

    @classmethod
    def parse(cls, written: object) -> Self:
        """Read a skills entry: a folder inside the checkout, or ``folder/*``.

        Args:
            written: The skills entry as the manifest wrote it.

        Returns:
            The skills entry, knowing which of the two kinds it is.

        Raises:
            ManifestError: If it is not a path that stays inside the checkout,
                or has a star anywhere but as its whole last part.
        """
        if not isinstance(written, str):
            raise ManifestError(f"{written!r} is not a path inside the checkout")
        path = PurePosixPath(written)
        if not path.parts or path.is_absolute() or ".." in path.parts:
            raise ManifestError(f"{written!r} is not a path inside the checkout")
        every_folder_inside = path.name == ANY_FOLDER
        folder = path.parent if every_folder_inside else path
        if ANY_FOLDER in str(folder):
            raise ManifestError(f"{written!r} may only end in '/{ANY_FOLDER}'")
        return cls(written, folder, every_folder_inside)


@dataclass(frozen=True)
class SkillSource:
    """A third-party repository, and which of its folders are skills to borrow.

    Attributes:
        name: The label the skill source is reported under.
        repository: The URL its checkout is cloned from.
        branch: The branch to check out.
        checkout: The folder its clone lives in.
        skills: Which folders of the checkout are the skills to borrow.
        exceptions: Names of skill folders to leave out of what ``skills``
            matches.
    """

    name: str
    repository: str
    branch: str
    checkout: Path
    skills: tuple[SkillsEntry, ...]
    exceptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Missing:
    """A skill source whose checkout folder is free: it is yet to be cloned."""

    source: SkillSource


@dataclass(frozen=True)
class _Cloned:
    """A skill source whose checkout folder holds a clone of its repository."""

    source: SkillSource


@dataclass(frozen=True)
class _Blocked:
    """A skill source whose checkout folder holds something else.

    Attributes:
        source: The skill source.
        blocker: What is in the way of its checkout.
    """

    source: SkillSource
    blocker: str


# What occupies a skill source's checkout folder. Only a blocked one has a
# blocker, and only one that is not blocked can be handed on to be cloned.
type _Unblocked = _Missing | _Cloned
type _CheckoutInspection = _Unblocked | _Blocked


@dataclass(frozen=True)
class _SkillFolders:
    """What a skill source's entries found in its checkout.

    Attributes:
        source: The skill source whose checkout was searched.
        folders: The skill folders to borrow.
        left_out: The skill folders found but left out, as exceptions of
            the skill source.
        unmatched: The skills entries that found no skill folder.
        unused_exceptions: The exceptions that no skill folder found has,
            as a misspelt one would be.
    """

    source: SkillSource
    folders: tuple[Path, ...]
    left_out: tuple[Path, ...]
    unmatched: tuple[str, ...]
    unused_exceptions: tuple[str, ...]

    @property
    def missing_reasons(self) -> tuple[str, ...]:
        """Say which skills entries found no skill folder, one reason each."""
        return tuple(
            f"{self.source.name} has no skill folder matching {skills_entry!r} "
            f"in {self.source.checkout}"
            for skills_entry in self.unmatched
        )

    @property
    def left_out_lines(self) -> tuple[str, ...]:
        """Report each skill folder that was left out, with its full path."""
        return tuple(
            f"left out: {folder} (an exception of {self.source.name})"
            for folder in self.left_out
        )

    @property
    def unused_exception_lines(self) -> tuple[str, ...]:
        """Report each exception that left nothing out."""
        return tuple(
            f"nothing to leave out: {self.source.name} has no skill folder "
            f"named {name!r}"
            for name in self.unused_exceptions
        )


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


def _skills_entries(written: Sequence[object], where: str) -> tuple[SkillsEntry, ...]:
    """Read a manifest entry's skills, naming the entry in any complaint."""
    try:
        return tuple(SkillsEntry.parse(skills_entry) for skills_entry in written)
    except ManifestError as error:
        raise ManifestError(f"{where}: {error}") from error


def _exception_names(written: object, where: str) -> tuple[str, ...]:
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
        skills=_skills_entries(skills, where),
        exceptions=_exception_names(entry.get("except", []), where),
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


def _inspect_checkout(source: SkillSource, git: Git) -> _CheckoutInspection:
    """Report whether a skill source's checkout is missing, cloned, or blocked."""
    checkout = source.checkout
    if not checkout.exists() and not checkout.is_symlink():
        return _Missing(source)
    if not checkout.is_dir():
        return _Blocked(source, f"{checkout} is not a folder")
    origin = git.origin_of(checkout)
    if origin is None:
        return _Blocked(source, f"{checkout} is not a checkout of {source.repository}")
    if origin != source.repository:
        return _Blocked(
            source, f"{checkout} is a checkout of {origin}, not {source.repository}"
        )
    return _Cloned(source)


def _can_be_borrowed(folder: Path) -> bool:
    """Tell whether ``folder`` is a skill to borrow, enabled or disabled.

    A disabled skill is still borrowed, so that enabling it later needs no
    new link.
    """
    return holds_skill(folder) or holds_disabled_skill(folder)


def _matching_folders(
    source: SkillSource, skills_entry: SkillsEntry
) -> tuple[Path, ...]:
    """List the skill folders one skills entry names in a cloned checkout."""
    folder = source.checkout / skills_entry.folder
    if not skills_entry.every_folder_inside:
        return (folder,) if _can_be_borrowed(folder) else ()
    if not folder.is_dir():
        return ()
    return tuple(sorted(child for child in folder.iterdir() if _can_be_borrowed(child)))


def _skill_folders(source: SkillSource) -> _SkillFolders:
    """Find the skill folders a skill source offers. Its checkout must exist."""
    matched: list[Path] = []
    unmatched: list[str] = []
    for skills_entry in source.skills:
        matches = _matching_folders(source, skills_entry)
        matched.extend(matches)
        if not matches:
            unmatched.append(skills_entry.written)
    # Two entries can name one folder; it is still one skill.
    distinct = tuple(dict.fromkeys(matched))
    names = {folder.name for folder in distinct}
    return _SkillFolders(
        source=source,
        folders=tuple(f for f in distinct if f.name not in source.exceptions),
        left_out=tuple(f for f in distinct if f.name in source.exceptions),
        unmatched=tuple(unmatched),
        unused_exceptions=tuple(n for n in source.exceptions if n not in names),
    )


def _skill_links(checkout: Path, folders: Sequence[Path]) -> tuple[Link, ...]:
    """List the link each skill folder gets in the skills folder of ``checkout``."""
    skills = checkout / SHARED_HOME / SKILLS_FOLDER
    return tuple(Link(skills / folder.name, folder) for folder in folders)


def _rules(text: str) -> tuple[str, ...]:
    """List the lines of an ignore file's text, bare of line endings and spaces.

    Only a line feed ends a line, as in git: a form feed stays inside its line.
    """
    return tuple(line.strip() for line in text.split("\n"))


def _missing_patterns(text: str, patterns: Sequence[str]) -> tuple[str, ...]:
    """List the patterns that the text of an ignore file does not hold yet."""
    present = set(_rules(text))
    return tuple(
        pattern for pattern in dict.fromkeys(patterns) if pattern not in present
    )


def _no_longer_ignored(text: str, patterns: Sequence[str]) -> tuple[str, ...]:
    """List the patterns that a later ``!`` line of the text stops ignoring.

    The last line about a path decides, as in git, so adding such a pattern
    to the block of borrowed skills might not ignore anything.
    """
    last = {rule: index for index, rule in enumerate(_rules(text))}
    return tuple(
        pattern
        for pattern in dict.fromkeys(patterns)
        if last.get(f"{NEGATION}{pattern}", -1) > last.get(pattern, -1)
    )


def _block_end(lines: Sequence[str]) -> int | None:
    """Find the line after the block of borrowed skills, or ``None`` without one.

    The block is the title this script writes and the comments and borrowed
    skills straight after it. A rule of the person's own under the skills
    folder, anywhere else in the file, is not part of it.
    """
    rules = [line.strip() for line in lines]
    title = next(
        (index for index, rule in enumerate(rules) if rule.startswith(IGNORE_TITLE)),
        None,
    )
    if title is None:
        return None
    end = title + 1
    while end < len(rules) and rules[end].startswith(("#", IGNORED_SKILLS_PREFIX)):
        end += 1
    return end


def _ignore_text_with(text: str, patterns: Sequence[str]) -> str:
    """Add ignore patterns for borrowed skills to the text of an ignore file.

    Each missing pattern goes at the end of the block of borrowed skills, or
    in a new block at the end when the text has none. Every line the text has
    is kept as it is, and what is added ends its lines the way the text does.
    Text that already holds every pattern is returned as it is.
    """
    missing = _missing_patterns(text, patterns)
    if not missing:
        return text
    line_end = "\r" if "\r\n" in text else ""
    if text and not text.endswith("\n"):
        text = f"{text}{line_end}\n"
    lines = text.split("\n")[:-1]
    added = [f"{pattern}{line_end}" for pattern in missing]
    block_end = _block_end(lines)
    if block_end is None:
        separator = [line_end] if lines and lines[-1].strip() else []
        header = [f"{line}{line_end}" for line in IGNORE_HEADER]
        updated = [*lines, *separator, *header, *added]
    else:
        updated = [*lines[:block_end], *added, *lines[block_end:]]
    return "".join(f"{line}\n" for line in updated)


@dataclass(frozen=True)
class IgnoreFile:
    """The file that tells git which paths of a checkout to leave untracked.

    Borrowing only ever adds to it: one pattern per borrowed skill, kept
    together in one commented block.

    Attributes:
        path: Where the file is. It need not exist yet.
    """

    path: Path

    def _text(self) -> str:
        """Read the file, taking a file that does not exist as empty.

        Line endings are read as they are, so that they can be kept.
        """
        if not self.path.exists() and not self.path.is_symlink():
            return ""
        try:
            return self.path.read_text(encoding="utf-8", newline="")
        except UnicodeDecodeError as error:
            raise IgnoreFileError(f"{self.path} is not UTF-8 text") from error
        except OSError as error:
            raise IgnoreFileError(
                f"{self.path} cannot be read: {error.strerror}"
            ) from error

    def _missing_from(self, text: str, patterns: Sequence[str]) -> tuple[str, ...]:
        """List the patterns ``text`` lacks, refusing any it stops ignoring."""
        unignored = _no_longer_ignored(text, patterns)
        if unignored:
            lines = ", ".join(f"{NEGATION}{pattern}" for pattern in unignored)
            raise IgnoreFileError(
                f"{self.path} stops ignoring what would be linked, with: {lines}"
            )
        return _missing_patterns(text, patterns)

    def missing(self, patterns: Sequence[str]) -> tuple[str, ...]:
        """List the patterns the file does not hold yet, without changing it.

        Args:
            patterns: The patterns it should hold.

        Returns:
            Those it lacks, each once, in the order asked.

        Raises:
            IgnoreFileError: If the file cannot be read, or a later ``!`` line
                of it stops ignoring one of the patterns.
        """
        return self._missing_from(self._text(), patterns)

    def add(self, patterns: Sequence[str]) -> None:
        """Add each pattern the file does not hold yet, creating it if need be.

        A pattern it already holds is left where it is, so adding the same
        patterns twice changes nothing the second time.

        Args:
            patterns: The patterns it should hold.

        Raises:
            IgnoreFileError: If the file cannot be read or written, or a later
                ``!`` line of it stops ignoring one of the patterns. The file
                is then left as it was.
        """
        text = self._text()
        missing = self._missing_from(text, patterns)
        if not missing:
            return
        try:
            self.path.write_text(
                _ignore_text_with(text, missing), encoding="utf-8", newline=""
            )
        except OSError as error:
            raise IgnoreFileError(
                f"{self.path} cannot be written: {error.strerror}"
            ) from error


@dataclass(frozen=True)
class _Borrowing:
    """Everything a run would do, decided before any of it is done.

    A dry run reports it and stops there; a real run carries it out first.

    Attributes:
        found: What each skill source that has a checkout offers.
        unread: The skill sources with no checkout to read, as in a dry run
            before their first clone.
        link_plan: The links to create, and whatever stands in their way.
        foreseen: Those links together with the ones ``unread`` will need for
            the skills they name outright. Only its conflicts are used, so
            that a conflict is seen before a clone wherever it can be.
        ignore_file: The file that keeps the links out of git.
        to_ignore: The patterns that file lacks.
    """

    found: tuple[_SkillFolders, ...]
    unread: tuple[SkillSource, ...]
    link_plan: LinkPlan
    foreseen: LinkPlan
    ignore_file: IgnoreFile
    to_ignore: tuple[str, ...]

    @property
    def refusal(self) -> tuple[str, ...]:
        """The lines that refuse the run, or none when it can go ahead.

        Every reason is given at once: each skill that is not in its checkout,
        then each conflict.
        """
        missing = refusal(
            "Nothing was linked. These skills are not in their checkouts:",
            MISSING_LABEL,
            [reason for folders in self.found for reason in folders.missing_reasons],
        )
        return (*missing, *self.foreseen.refusal)

    def lines(self, *, dry_run: bool) -> tuple[str, ...]:
        """Report every link, exception, and ignore pattern, in that order.

        Args:
            dry_run: Word what is not in place yet as something that would be
                done, not something that was.
        """
        ignored = "would ignore" if dry_run else "ignored"
        return (
            *self.link_plan.lines(dry_run=dry_run),
            *(line for folders in self.found for line in folders.left_out_lines),
            *(
                line
                for folders in self.found
                for line in folders.unused_exception_lines
            ),
            *(
                f"would link: {skills_entry.written!r} from {source.checkout} "
                "once cloned"
                for source in self.unread
                for skills_entry in source.skills
            ),
            *(
                f"{ignored}: {pattern} in {self.ignore_file.path}"
                for pattern in self.to_ignore
            ),
        )

    def carry_out(self) -> None:
        """Ignore the links, then create them: the one step that changes anything.

        The ignore file is written first, so a run that cannot write it stops
        before any link exists, and git is never shown a link it was not told
        to ignore.

        Raises:
            IgnoreFileError: If the ignore file cannot be written. No link has
                been created then.
        """
        self.ignore_file.add(self.to_ignore)
        create_links(self.link_plan)


def _named_folders(source: SkillSource) -> tuple[Path, ...]:
    """List the skill folders a skill source names outright, cloned or not.

    Where they would be linked is known before the clone. What a skills entry
    for every folder inside a folder stands for is not.
    """
    return tuple(
        source.checkout / skills_entry.folder
        for skills_entry in source.skills
        if not skills_entry.every_folder_inside
        and skills_entry.folder.name not in source.exceptions
    )


def _plan_borrowing(
    checkout: Path, cloned: Sequence[SkillSource], unread: Sequence[SkillSource]
) -> _Borrowing:
    """Decide what a run would do with the checkouts it can read.

    Only reads: the checkouts of ``cloned``, the destinations of the links, and
    the ignore file of ``checkout``.

    Raises:
        IgnoreFileError: If the ignore file cannot be read, or stops ignoring
            one of the links.
    """
    found = tuple(_skill_folders(source) for source in cloned)
    wanted = [folder for folders in found for folder in folders.folders]
    named = [folder for source in unread for folder in _named_folders(source)]
    link_plan = plan_links(_skill_links(checkout, wanted))
    foreseen = plan_links(_skill_links(checkout, [*wanted, *named]))
    ignore_file = IgnoreFile(checkout / IGNORE_FILE)
    to_ignore = ignore_file.missing(
        [link.destination.relative_to(checkout).as_posix() for link in link_plan.links]
    )
    return _Borrowing(found, tuple(unread), link_plan, foreseen, ignore_file, to_ignore)


def _elapsed(seconds: float) -> str:
    """Format a duration for a report line."""
    return f"{seconds:.1f}s"


def _count(number: int, noun: str) -> str:
    """Format a count with its noun, plural unless there is exactly one."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _refused(*lines: str) -> Result:
    """End a run that changes nothing more, with the lines that say why."""
    return Result(EXIT_REFUSED, lines)


def _clone_missing(
    inspections: Sequence[_Unblocked],
    git: Git,
    *,
    dry_run: bool,
    clock: Clock,
    report: Report,
) -> tuple[SkillSource, ...]:
    """Clone every missing checkout, reporting one numbered step per source.

    Returns:
        The skill sources whose checkouts exist afterwards, which in a dry run
        leaves out those it would have cloned.

    Raises:
        CloneError: As soon as one clone fails, naming its step and how long
            it took. The checkouts cloned before it are kept.
    """
    cloned: list[SkillSource] = []
    for position, inspection in enumerate(inspections, start=1):
        source = inspection.source
        step = f"[{position}/{len(inspections)}] {source.name}"
        if isinstance(inspection, _Cloned):
            report(f"{step}: already cloned at {source.checkout}")
            cloned.append(source)
            continue
        route = f"{source.repository} into {source.checkout}"
        if dry_run:
            report(f"{step}: would clone {route}")
            continue
        report(f"{step}: cloning {route}")
        started = clock()
        try:
            git.clone(source.repository, source.branch, source.checkout)
        except CloneError as error:
            took = _elapsed(clock() - started)
            raise CloneError(f"{step}: clone failed after {took}: {error}") from error
        report(f"{step}: cloned in {_elapsed(clock() - started)}")
        cloned.append(source)
    return tuple(cloned)


def borrow_skills(
    checkout: Path,
    sources: Sequence[SkillSource],
    git: Git,
    *,
    dry_run: bool,
    clock: Clock,
    report: Report,
) -> Result:
    """Clone each missing skill source, then link every skill into ``checkout``.

    Everything the run would do is decided before any of it is done, twice:
    once before anything is cloned, with the checkouts that exist, and again
    after cloning if that added a checkout. A conflict or a missing skill that
    can be seen before cloning therefore stops the run with nothing cloned;
    one that only a new checkout reveals stops it with nothing linked or
    ignored. A dry run reports the decision and stops. A real run writes the
    ignore file before it creates a link, so no link is ever left for git to
    pick up.

    Args:
        checkout: The root folder of the primary checkout.
        sources: The skill sources to borrow from.
        git: What clones a repository and names a checkout's origin.
        dry_run: Report what would change without changing anything.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each step of cloning as soon as it is known, so that
            it stays in order with git's own progress meter.

    Returns:
        Exit code 0 with one line per link, exception, and ignore pattern and
        a summary, when every skill is linked and ignored. Exit code 1 with
        the lines that say why, when a conflict, a missing skill, a failed
        clone, or an ignore file that cannot be used stopped the run.

    Raises:
        OSError: If a checkout cannot be searched or a link cannot be created.
            The ignore file may then hold patterns for links that do not
            exist yet, which is harmless; running it again finishes the job.
    """
    started = clock()
    inspections = tuple(_inspect_checkout(source, git) for source in sources)
    blocked = refusal(
        "Nothing was cloned or linked. Move these out of the way and run it again:",
        CONFLICT_LABEL,
        [
            inspection.blocker
            for inspection in inspections
            if isinstance(inspection, _Blocked)
        ],
    )
    if blocked:
        return _refused(*blocked)

    def plan(readable: Sequence[SkillSource]) -> _Borrowing:
        """Decide what the run would do, reading only ``readable`` checkouts."""
        unread = tuple(source for source in sources if source not in readable)
        return _plan_borrowing(checkout, readable, unread)

    unblocked = tuple(
        inspection for inspection in inspections if not isinstance(inspection, _Blocked)
    )
    already_cloned = tuple(
        inspection.source for inspection in unblocked if isinstance(inspection, _Cloned)
    )
    try:
        borrowing = plan(already_cloned)
        if borrowing.refusal:
            return _refused(*borrowing.refusal)
        cloned = _clone_missing(
            unblocked, git, dry_run=dry_run, clock=clock, report=report
        )
        if cloned != already_cloned:
            borrowing = plan(cloned)
            if borrowing.refusal:
                return _refused(*borrowing.refusal)
        if not dry_run:
            borrowing.carry_out()
    except CloneError as error:
        return _refused(
            str(error),
            "Nothing was linked. Checkouts already cloned are kept, so fix the "
            "problem and run it again.",
        )
    except IgnoreFileError as error:
        return _refused(
            f"Nothing was linked, because the links cannot be ignored: {error}"
        )

    took = _elapsed(clock() - started)
    if dry_run:
        ending: tuple[str, ...] = (f"Dry run finished in {took}: nothing was changed.",)
    else:
        ending = (
            f"Borrowed {_count(len(borrowing.link_plan.links), 'skill')} from "
            f"{_count(len(sources), 'skill source')} in {took}.",
            f"Run `{LINK_AGENT_FILES_COMMAND}` to link them into your agent homes.",
        )
    return Result(EXIT_OK, (*borrowing.lines(dry_run=dry_run), *ending))


def run(
    checkout: Path,
    home: Path,
    manifest: Path,
    git: Git,
    *,
    clock: Clock,
    report: Report,
    dry_run: bool = False,
) -> Result:
    """Borrow the skills of every skill source listed in a manifest file.

    Args:
        checkout: The root folder of the checkout the script belongs to.
        home: The person's home folder.
        manifest: The file listing the skill sources.
        git: What clones a repository and names a checkout's origin.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each step of cloning as soon as it is known.
        dry_run: Report what would change without changing anything.

    Returns:
        The exit code and the lines to report, as ``borrow_skills`` describes.
        Running from a linked worktree is refused, because the links would be
        created where no agent home looks and would vanish with the worktree.
        A manifest that cannot be read or used is refused too.

    Raises:
        OSError: If a checkout cannot be searched or a link cannot be created,
            as ``borrow_skills`` describes.
    """
    wrong_checkout = worktree_refusal(checkout)
    if wrong_checkout:
        return _refused(*wrong_checkout)
    try:
        text = manifest.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return _refused(
            f"Cannot read the skill sources in {manifest}: it is not UTF-8 text"
        )
    except OSError as error:
        return _refused(f"Cannot read the skill sources in {manifest}: {error}")
    try:
        sources = parse_manifest(text, home)
    except ManifestError as error:
        return _refused(f"Cannot use the skill sources in {manifest}: {error}")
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
            The URL of its ``origin`` remote as the checkout stores it, which
            is the URL it was cloned from, or ``None`` when the folder is not
            the root of a checkout or has no such remote.
        """
        # Without this, git would answer for whatever checkout encloses the folder.
        if not (checkout / GIT_ENTRY).exists():
            return None
        # `git remote get-url` would answer with the URL as a `url.*.insteadOf`
        # rule rewrites it, which is not the URL a manifest names.
        completed = subprocess.run(
            [
                "git",
                "-C",
                str(checkout),
                "config",
                "--local",
                "--get",
                "remote.origin.url",
            ],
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
        checkout: The checkout to borrow into, whose manifest is read; the
            one holding this script.

    Returns:
        The process exit code: 0 on success, 1 when the run was refused.
    """
    arguments = _parse_arguments(argv)
    home = Path.home() if arguments.home is None else arguments.home
    return print_result(
        run(
            checkout,
            home.expanduser().absolute(),
            checkout / MANIFEST,
            SubprocessGit(),
            clock=time.monotonic,
            report=_print_now,
            dry_run=arguments.dry_run,
        )
    )


if __name__ == "__main__":
    sys.exit(main())
