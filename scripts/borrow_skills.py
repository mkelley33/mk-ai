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
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from checkout import (
    DEFAULT_CHECKOUT,
    holds_disabled_skill,
    holds_skill,
    skills_folder,
    worktree_refusal,
)
from git_checkouts import CloneError, Git, GitError, SubprocessGit
from ignore_file import IGNORE_FILE, IgnoreFile, IgnoreFileError
from links import Link, LinkError, LinkPlan, create_links, plan_links
from result import (
    CONFLICT_LABEL,
    EXIT_OK,
    EXIT_REFUSED,
    MISSING_LABEL,
    Result,
    print_result,
    refusal,
)
from skill_sources import (
    MANIFEST,
    ManifestError,
    SkillsEntry,
    SkillSource,
    parse_manifest,
)

LINK_AGENT_FILES_COMMAND = "uv run python scripts/link_agent_files.py"
CLONES_ARE_KEPT = (
    "Nothing was linked. Checkouts already cloned are kept, so fix the problem "
    "and run it again."
)
DONE_SO_FAR_IS_KEPT = (
    f"What was already cloned, added to {IGNORE_FILE}, and linked is kept, so "
    "fix the problem and run it again."
)

type Clock = Callable[[], float]
type Report = Callable[[str], None]


@dataclass(frozen=True, kw_only=True)
class Surroundings:
    """What a run reaches outside itself through: git, the time, the screen.

    A run is handed the three together, and a test hands in stand-ins.

    Attributes:
        git: What clones a repository, names a checkout's origin, and says
            which paths git would not ignore.
        clock: Returns the current time in seconds, to measure elapsed time.
        report: Receives each step of cloning as soon as it is known, so that
            it stays in order with git's own progress meter.
    """

    git: Git
    clock: Clock
    report: Report


@dataclass(frozen=True)
class _Unblocked:
    """A skill source whose checkout folder is free, or holds its clone.

    Attributes:
        source: The skill source.
        has_clone: Whether the clone is there. If not, it is yet to be made.
    """

    source: SkillSource
    has_clone: bool


@dataclass(frozen=True)
class _Blocked:
    """What is in the way of a skill source whose checkout folder is taken.

    Attributes:
        blocker: What its checkout folder holds instead of its clone.
    """

    blocker: str


@dataclass(frozen=True)
class _Checkouts:
    """What occupies the checkout folder of every skill source.

    The blocked are told apart from the rest once, when this is made. Only a
    blocked one has a blocker, and only the others can be handed on to be
    cloned.

    Attributes:
        unblocked: The skill sources whose checkout is free or cloned, in the
            order they were listed.
        blockers: What is in the way of the checkout of each of the others.
    """

    unblocked: tuple[_Unblocked, ...]
    blockers: tuple[str, ...]

    @property
    def cloned(self) -> tuple[SkillSource, ...]:
        """The skill sources whose checkouts are there to be read."""
        return tuple(
            unblocked.source for unblocked in self.unblocked if unblocked.has_clone
        )

    @property
    def refusal(self) -> tuple[str, ...]:
        """The lines that refuse the run, or none when no checkout is blocked."""
        return refusal(
            "Nothing was cloned or linked. Move these out of the way and run it again:",
            CONFLICT_LABEL,
            self.blockers,
        )


@dataclass(frozen=True)
class _Offer:
    """What a skill source offers: what its skills entries name in its checkout.

    Attributes:
        source: The skill source whose checkout was searched.
        to_borrow: The skill folders to borrow.
        left_out: The skill folders found but left out, as exceptions of
            the skill source.
        unmatched: The skills entries that found no skill folder.
        unused_exceptions: The exceptions that no skill folder found has,
            as a misspelt one would be.
    """

    source: SkillSource
    to_borrow: tuple[Path, ...]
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


def _inspect_checkout(source: SkillSource, git: Git) -> _Unblocked | _Blocked:
    """Report whether a skill source's checkout is missing, cloned, or blocked."""
    checkout = source.checkout
    if not checkout.exists() and not checkout.is_symlink():
        return _Unblocked(source, has_clone=False)
    if not checkout.is_dir():
        return _Blocked(f"{checkout} is not a folder")
    origin = git.origin_of(checkout)
    if origin is None:
        return _Blocked(f"{checkout} is not a checkout of {source.repository}")
    if origin != source.repository:
        return _Blocked(
            f"{checkout} is a checkout of {origin}, not {source.repository}"
        )
    return _Unblocked(source, has_clone=True)


def _inspect_checkouts(sources: Sequence[SkillSource], git: Git) -> _Checkouts:
    """Report what occupies the checkout folder of each skill source."""
    inspections = tuple(_inspect_checkout(source, git) for source in sources)
    return _Checkouts(
        unblocked=tuple(
            inspection
            for inspection in inspections
            if isinstance(inspection, _Unblocked)
        ),
        blockers=tuple(
            inspection.blocker
            for inspection in inspections
            if isinstance(inspection, _Blocked)
        ),
    )


class _UnsearchableError(RuntimeError):
    """A folder of a skill source's checkout could not be searched for skills."""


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
    try:
        children = sorted(folder.iterdir())
    except OSError as error:
        raise _UnsearchableError(f"{folder} could not be searched: {error}") from error
    return tuple(child for child in children if _can_be_borrowed(child))


def _offer_of(source: SkillSource) -> _Offer:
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
    return _Offer(
        source=source,
        to_borrow=tuple(f for f in distinct if f.name not in source.exceptions),
        left_out=tuple(f for f in distinct if f.name in source.exceptions),
        unmatched=tuple(unmatched),
        unused_exceptions=tuple(n for n in source.exceptions if n not in names),
    )


def _skill_links(checkout: Path, folders: Sequence[Path]) -> tuple[Link, ...]:
    """List the link each skill folder gets in the skills folder of ``checkout``."""
    skills = skills_folder(checkout)
    return tuple(Link(skills / folder.name, folder) for folder in folders)


@dataclass(frozen=True)
class _Borrowing:
    """Everything a run would do, decided before any of it is done.

    A dry run reports it and stops there; a real run carries it out first.

    Attributes:
        offers: What each skill source that has a checkout offers.
        without_checkout: The skill sources with no checkout to read, as in a
            dry run before their first clone.
        link_plan: The links to create, and whatever stands in their way.
        known_link_plan: A plan for every link known so far: those of
            ``link_plan``, and the ones the skill sources without a checkout
            will need for the skills they name outright. Only its conflicts
            are used, so that a conflict is seen before a clone wherever it
            can be.
        ignore_file: The file that keeps the links out of git.
        patterns: The pattern of every link, which is its path inside the
            checkout the ignore file belongs to.
        to_ignore: Those of the patterns that file lacks.
        ignore_refusal: The lines that say why the ignore file cannot be used
            as it stands, or none when it can.
    """

    offers: tuple[_Offer, ...]
    without_checkout: tuple[SkillSource, ...]
    link_plan: LinkPlan
    known_link_plan: LinkPlan
    ignore_file: IgnoreFile
    patterns: tuple[str, ...]
    to_ignore: tuple[str, ...]
    ignore_refusal: tuple[str, ...]

    @property
    def refusal(self) -> tuple[str, ...]:
        """The lines that refuse the run, or none when it can go ahead.

        Every reason is given at once: each skill that is not in its checkout,
        then each conflict, then an ignore file that cannot be used.
        """
        missing = refusal(
            "Nothing was linked. These skills are not in their checkouts:",
            MISSING_LABEL,
            [reason for offer in self.offers for reason in offer.missing_reasons],
        )
        return (*missing, *self.known_link_plan.refusal, *self.ignore_refusal)

    def lines(self, *, dry_run: bool) -> tuple[str, ...]:
        """Report every link, exception, and ignore pattern, in that order.

        Args:
            dry_run: Word what is not in place yet as something that would be
                done, not something that was.
        """
        ignored = "would ignore" if dry_run else "ignored"
        return (
            *self.link_plan.lines(dry_run=dry_run),
            *(line for offer in self.offers for line in offer.left_out_lines),
            *(line for offer in self.offers for line in offer.unused_exception_lines),
            *(
                f"would link: {skills_entry.written!r} from {source.checkout} "
                "once cloned"
                for source in self.without_checkout
                for skills_entry in source.skills
            ),
            *(
                f"{ignored}: {pattern} in {self.ignore_file.path}"
                for pattern in self.to_ignore
            ),
        )

    def carry_out(self, git: Git) -> None:
        """Ignore the links, then create them: the one step that changes anything.

        The ignore file is written first, and git is then asked whether it
        really ignores every link, so a run that cannot make it do so stops
        before any link exists. Git is never shown a link it does not ignore.

        Args:
            git: What says which paths git would not ignore.

        Raises:
            IgnoreFileError: If the ignore file cannot be written, or git
                would still not ignore one of the links. No link has been
                created then.
            GitError: If git could not be asked. No link has been created.
            LinkError: If a link cannot be created after all. The links
                created before it stay.
        """
        self.ignore_file.add(self.to_ignore)
        exposed = git.unignored(self.ignore_file.path.parent, self.patterns)
        if exposed:
            raise IgnoreFileError(
                f"git would still not ignore {', '.join(exposed)}; look for a rule "
                f"that takes them back out, in {self.ignore_file.path} or in "
                "another ignore file"
            )
        create_links(self.link_plan)


def _cannot_be_ignored(error: IgnoreFileError) -> str:
    """Word the refusal of a run whose links cannot be kept out of git."""
    return f"Nothing was linked, because the links cannot be ignored: {error}"


def _could_not_ask_git(error: GitError) -> str:
    """Word the refusal of a run that git gave no answer to."""
    return f"Nothing was linked, because git could not answer: {error}"


class _InTheWayError(RuntimeError):
    """A run found something in its way before it linked or ignored anything.

    Attributes:
        lines: The lines that say what, as the plan worded them.
    """

    def __init__(self, lines: tuple[str, ...]) -> None:
        """Keep the lines that say what is in the way."""
        super().__init__("\n".join(lines))
        self.lines = lines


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
    checkout: Path,
    cloned: Sequence[SkillSource],
    without_checkout: Sequence[SkillSource],
) -> _Borrowing:
    """Decide what a run would do with the checkouts it can read.

    Only reads: the checkout of each skill source in ``cloned``, the
    destinations of the links, and the ignore file of the primary checkout. An
    ignore file that cannot be read, or that stops ignoring one of the links,
    becomes part of the refusal, beside whatever else stands in the way.
    """
    offers = tuple(_offer_of(source) for source in cloned)
    wanted = [folder for offer in offers for folder in offer.to_borrow]
    named = [folder for source in without_checkout for folder in _named_folders(source)]
    link_plan = plan_links(_skill_links(checkout, wanted))
    known_link_plan = plan_links(_skill_links(checkout, [*wanted, *named]))
    ignore_file = IgnoreFile(checkout / IGNORE_FILE)
    patterns = tuple(
        link.destination.relative_to(checkout).as_posix() for link in link_plan.links
    )
    try:
        to_ignore = ignore_file.missing(patterns)
        ignore_refusal: tuple[str, ...] = ()
    except IgnoreFileError as error:
        to_ignore = ()
        ignore_refusal = (_cannot_be_ignored(error),)
    return _Borrowing(
        offers=offers,
        without_checkout=tuple(without_checkout),
        link_plan=link_plan,
        known_link_plan=known_link_plan,
        ignore_file=ignore_file,
        patterns=patterns,
        to_ignore=to_ignore,
        ignore_refusal=ignore_refusal,
    )


def _elapsed(seconds: float) -> str:
    """Format a duration for a report line."""
    return f"{seconds:.1f}s"


def _count(number: int, noun: str) -> str:
    """Format a count with its noun, plural unless there is exactly one."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _clone_missing(
    unblocked: Sequence[_Unblocked], surroundings: Surroundings, *, dry_run: bool
) -> tuple[SkillSource, ...]:
    """Clone every missing checkout, reporting one numbered step per source.

    Args:
        unblocked: The skill sources whose checkout is free or cloned.
        surroundings: The git that clones, the clock that times each clone,
            and what receives each step.
        dry_run: Report each clone that would be made without making it.

    Returns:
        The skill sources whose checkouts exist afterwards, which in a dry run
        leaves out those it would have cloned.

    Raises:
        CloneError: As soon as one clone fails, naming its step and how long
            it took. The checkouts cloned before it are kept.
    """
    git, clock, report = surroundings.git, surroundings.clock, surroundings.report
    cloned: list[SkillSource] = []
    for position, inspected in enumerate(unblocked, start=1):
        source = inspected.source
        step = f"[{position}/{len(unblocked)}] {source.name}"
        if inspected.has_clone:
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


def _ending(
    borrowing: _Borrowing, source_count: int, took: str, *, dry_run: bool
) -> tuple[str, ...]:
    """Word the last lines of a run that went through: its summary."""
    if dry_run:
        return (f"Dry run finished in {took}: nothing was changed.",)
    return (
        f"Borrowed {_count(len(borrowing.link_plan.links), 'skill')} from "
        f"{_count(source_count, 'skill source')} in {took}.",
        f"Run `{LINK_AGENT_FILES_COMMAND}` to link them into your agent homes.",
    )


def _stopped(
    lines: tuple[str, ...], surroundings: Surroundings, started: float
) -> Result:
    """End a run that was stopped: the lines that say why, then how long it took."""
    took = _elapsed(surroundings.clock() - started)
    return Result(EXIT_REFUSED, (*lines, f"Stopped after {took}."))


def _carry_through(
    checkout: Path,
    sources: Sequence[SkillSource],
    surroundings: Surroundings,
    *,
    dry_run: bool,
) -> _Borrowing:
    """Decide a run, clone what is missing, decide again, and carry it out.

    Returns:
        What the run did, or what a dry run would do.

    Raises:
        _InTheWayError: If something is in the way. Nothing was cloned when
            it could be seen before cloning, and nothing was linked or
            ignored either way.
        CloneError: If a clone failed. Nothing was linked or ignored.
        IgnoreFileError: If the links cannot be kept out of git. No link was
            created.
        GitError: If git gave no answer. No link was created.
        _UnsearchableError: If a skill source's checkout cannot be searched.
        LinkError: If a link cannot be created. The ignore file may then
            hold patterns for links that do not exist yet, which is harmless.
    """
    checkouts = _inspect_checkouts(sources, surroundings.git)

    def plan(readable: Sequence[SkillSource]) -> _Borrowing:
        """Decide what the run would do, reading only ``readable`` checkouts."""
        without_checkout = tuple(source for source in sources if source not in readable)
        return _plan_borrowing(checkout, readable, without_checkout)

    borrowing = plan(checkouts.cloned)
    in_the_way = (*checkouts.refusal, *borrowing.refusal)
    if in_the_way:
        raise _InTheWayError(in_the_way)
    cloned = _clone_missing(checkouts.unblocked, surroundings, dry_run=dry_run)
    if cloned != checkouts.cloned:
        borrowing = plan(cloned)
        if borrowing.refusal:
            raise _InTheWayError(borrowing.refusal)
    if not dry_run:
        borrowing.carry_out(surroundings.git)
    return borrowing


def borrow_skills(
    checkout: Path,
    sources: Sequence[SkillSource],
    surroundings: Surroundings,
    *,
    dry_run: bool,
) -> Result:
    """Clone each missing skill source, then link every skill into ``checkout``.

    Everything the run would do is decided before any of it is done, twice:
    once before anything is cloned, with the skill sources' checkouts that
    exist, and again after cloning if that added one. Whatever can be seen to
    be in the way before cloning therefore stops the run with nothing cloned,
    and all of it is listed together: a blocked checkout, a conflict, a
    missing skill, an ignore file that cannot be used. What only a new
    checkout reveals stops the run with nothing linked or ignored. A dry run
    reports the decision and stops. A real run writes the ignore file and asks
    git whether it ignores every link before it creates one, so no link is
    ever left for git to pick up.

    Args:
        checkout: The root folder of the primary checkout.
        sources: The skill sources to borrow from.
        surroundings: The git, the clock, and what receives each step of
            cloning as soon as it is known.
        dry_run: Report what would change without changing anything.

    Returns:
        Exit code 0 with one line per link, exception, and ignore pattern and
        a summary, when every skill is linked and ignored. Exit code 1 with
        the lines that say why and how long the run took, when it was stopped:
        by a conflict, a missing skill, a failed clone, a link that cannot be
        kept out of git, git giving no answer, a skill source's checkout that
        could not be searched, or a link that could not be created. A run
        stopped after it wrote the ignore file leaves the patterns there, for
        links that may not exist yet, which is harmless; running it again
        finishes the job. An error of ``report`` itself is not caught.
    """
    started = surroundings.clock()
    try:
        borrowing = _carry_through(checkout, sources, surroundings, dry_run=dry_run)
    except _InTheWayError as error:
        stopped = error.lines
    except CloneError as error:
        stopped = (str(error), CLONES_ARE_KEPT)
    except IgnoreFileError as error:
        stopped = (_cannot_be_ignored(error),)
    except GitError as error:
        stopped = (_could_not_ask_git(error),)
    except (_UnsearchableError, LinkError) as error:
        stopped = (f"Stopped: {error}", DONE_SO_FAR_IS_KEPT)
    else:
        took = _elapsed(surroundings.clock() - started)
        ending = _ending(borrowing, len(sources), took, dry_run=dry_run)
        return Result(EXIT_OK, (*borrowing.lines(dry_run=dry_run), *ending))
    return _stopped(stopped, surroundings, started)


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
        checkout: The root folder of the checkout the script belongs to.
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
        return _stopped(wrong_checkout, surroundings, started)
    try:
        text = manifest.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        unreadable = (
            f"Cannot read the skill sources in {manifest}: it is not UTF-8 text"
        )
        return _stopped((unreadable,), surroundings, started)
    except OSError as error:
        unreadable = f"Cannot read the skill sources in {manifest}: {error}"
        return _stopped((unreadable,), surroundings, started)
    try:
        sources = parse_manifest(text, home)
    except ManifestError as error:
        unusable = f"Cannot use the skill sources in {manifest}: {error}"
        return _stopped((unusable,), surroundings, started)
    return borrow_skills(checkout, sources, surroundings, dry_run=dry_run)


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
            Surroundings(git=SubprocessGit(), clock=time.monotonic, report=_print_now),
            dry_run=arguments.dry_run,
        )
    )


if __name__ == "__main__":
    sys.exit(main())
