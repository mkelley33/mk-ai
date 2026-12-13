"""Everything a run of borrowing would do, decided before any of it is done.

Planning only reads. The plan says which links to create, which patterns the
ignore file lacks, and why the run must be refused, if it must. Carrying the
plan out is the one step that changes anything.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from borrowing.git_checkouts import Git
from borrowing.ignore_file import IGNORE_FILE, IgnoreFile, IgnoreFileError
from borrowing.skill_offers import Offer, offer_of
from borrowing.skill_sources import SkillSource
from shared.checkout import skills_folder
from shared.link_plans import LinkPlan, create_links, plan_links
from shared.links import Link
from shared.result import MISSING_LABEL, refusal


def _skill_links(checkout: Path, folders: Sequence[Path]) -> tuple[Link, ...]:
    """List the link each skill folder gets in the skills folder of ``checkout``."""
    skills = skills_folder(checkout)
    return tuple(Link(skills / folder.name, folder) for folder in folders)


@dataclass(frozen=True)
class Borrowing:
    """Everything a run would do, decided before any of it is done.

    A dry run reports it and stops there; a real run carries it out first.

    Attributes:
        offers: What each skill source offers whose checkout is at its pinned
            commit.
        without_checkout: The skill sources with no checkout to read, as in a
            dry run before their first clone.
        to_switch: The skill sources whose checkout is at another commit than
            the pinned one, as in a dry run before it is switched.
        link_plan: The links to create, and whatever stands in their way.
        known_link_plan: A plan for every link known so far: those of
            ``link_plan``, and the ones the other skill sources will need for
            the skills they name outright. Only its conflicts are used, so
            that a conflict is seen before a clone or a switch wherever it
            can be.
        ignore_file: The file that keeps the links out of git.
        patterns: The pattern of every link, which is its path inside the
            checkout the ignore file belongs to.
        to_ignore: Those of the patterns that file lacks.
        ignore_refusal: The lines that say why the ignore file cannot be used
            as it stands, or none when it can.
    """

    offers: tuple[Offer, ...]
    without_checkout: tuple[SkillSource, ...]
    to_switch: tuple[SkillSource, ...]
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
            *_awaited_lines(self.without_checkout, "cloned"),
            *_awaited_lines(self.to_switch, "switched"),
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


def cannot_be_ignored(error: IgnoreFileError) -> str:
    """Word the refusal of a run whose links cannot be kept out of git."""
    return f"Nothing was linked, because the links cannot be ignored: {error}"


def _awaited_lines(sources: Sequence[SkillSource], awaited: str) -> tuple[str, ...]:
    """Report what would be linked from checkouts that cannot be read yet."""
    return tuple(
        f"would link: {skills_entry.written!r} from {source.checkout} once {awaited}"
        for source in sources
        for skills_entry in source.skills
    )


def _named_folders(source: SkillSource) -> tuple[Path, ...]:
    """List the skill folders a skill source names outright, readable or not.

    Where they would be linked is known before the clone or the switch. What a
    skills entry for every folder inside a folder stands for is not.
    """
    return tuple(
        source.checkout / skills_entry.folder
        for skills_entry in source.skills
        if not skills_entry.every_folder_inside
        and skills_entry.folder.name not in source.exceptions
    )


def plan_borrowing(
    checkout: Path,
    ready: Sequence[SkillSource],
    *,
    without_checkout: Sequence[SkillSource] = (),
    to_switch: Sequence[SkillSource] = (),
) -> Borrowing:
    """Decide what a run would do with the checkouts it can read.

    Only reads: the checkout of each skill source in ``ready``, the
    destinations of the links, and the ignore file of the primary checkout. An
    ignore file that cannot be read, or that stops ignoring one of the links,
    becomes part of the refusal, beside whatever else stands in the way.

    Args:
        checkout: The root folder of the primary checkout.
        ready: The skill sources whose checkouts are at their pinned commits,
            and so hold what will be linked.
        without_checkout: The skill sources with no checkout to read yet.
        to_switch: The skill sources whose checkout is at another commit.

    Returns:
        What the run would do, and why it must be refused, if it must.

    Raises:
        UnsearchableError: If a skill source's checkout cannot be searched.
    """
    offers = tuple(offer_of(source) for source in ready)
    wanted = [folder for offer in offers for folder in offer.to_borrow]
    unread = (*without_checkout, *to_switch)
    named = [folder for source in unread for folder in _named_folders(source)]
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
        ignore_refusal = (cannot_be_ignored(error),)
    return Borrowing(
        offers=offers,
        without_checkout=tuple(without_checkout),
        to_switch=tuple(to_switch),
        link_plan=link_plan,
        known_link_plan=known_link_plan,
        ignore_file=ignore_file,
        patterns=patterns,
        to_ignore=to_ignore,
        ignore_refusal=ignore_refusal,
    )
