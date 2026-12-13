"""Tests for carrying a plan of borrowing out: ignoring its links, then linking."""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from borrowing.carrying_out import carry_out
from borrowing.ignore_file import IgnoreFileError
from borrowing.plan import Borrowing, plan_borrowing
from borrowing.skill_sources import SkillsEntry, SkillSource
from shared.link_plans import LinkError

ALPHA = ".agents/skills/alpha"
BETA = ".agents/skills/beta"


class GitAskedWhatItIgnores:
    """A stand-in for git that is only ever asked what it would not ignore."""

    def __init__(self, exposed: Sequence[str] = ()) -> None:
        """Know the paths git would not ignore, whatever the ignore file says."""
        self.exposed = tuple(exposed)
        self.asked: list[tuple[Path, tuple[str, ...]]] = []
        self.ignored_when_asked: list[str] = []

    def unignored(self, checkout: Path, paths: Sequence[str]) -> tuple[str, ...]:
        """Keep what was asked, and answer with the exposed paths among it.

        What the ignore file held at that moment is kept too, so a test can
        tell whether it was written before git was asked.
        """
        self.asked.append((checkout, tuple(paths)))
        ignore_file = checkout / ".gitignore"
        if ignore_file.exists():
            self.ignored_when_asked.extend(ignore_file.read_text().splitlines())
        return tuple(path for path in paths if path in self.exposed)


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """A primary checkout that has borrowed nothing yet."""
    root = tmp_path / "checkout"
    (root / ".agents" / "skills").mkdir(parents=True)
    return root


@pytest.fixture
def source(tmp_path: Path) -> SkillSource:
    """A skill source whose checkout holds the skills alpha and beta."""
    folder = tmp_path / "foss" / "demo"
    for name in ("alpha", "beta"):
        (folder / name).mkdir(parents=True)
        (folder / name / "SKILL.md").write_text(f"# {name}\n")
    return SkillSource(
        name="demo",
        repository="git@example.com:someone/demo.git",
        branch="main",
        commit="1" * 40,
        checkout=folder,
        skills=(SkillsEntry.parse("*"),),
    )


@pytest.fixture
def borrowing(checkout: Path, source: SkillSource) -> Borrowing:
    """The plan to borrow both skills of the skill source."""
    return plan_borrowing(checkout, [source])


def test_planning_alone_changes_nothing(checkout: Path, borrowing: Borrowing) -> None:
    assert not (checkout / ".gitignore").exists()
    assert list((checkout / ".agents" / "skills").iterdir()) == []


def test_every_link_is_ignored_and_created(
    checkout: Path, source: SkillSource, borrowing: Borrowing
) -> None:
    carry_out(borrowing, GitAskedWhatItIgnores())

    ignored = (checkout / ".gitignore").read_text().splitlines()
    assert ALPHA in ignored
    assert BETA in ignored
    assert (checkout / ALPHA).readlink() == source.checkout / "alpha"
    assert (checkout / BETA).readlink() == source.checkout / "beta"


def test_git_is_asked_about_every_link(checkout: Path, borrowing: Borrowing) -> None:
    git = GitAskedWhatItIgnores()

    carry_out(borrowing, git)

    assert git.asked == [(checkout, (ALPHA, BETA))]


def test_ignore_file_is_written_before_git_is_asked(
    checkout: Path, borrowing: Borrowing
) -> None:
    git = GitAskedWhatItIgnores()

    carry_out(borrowing, git)

    assert ALPHA in git.ignored_when_asked
    assert BETA in git.ignored_when_asked


def test_link_already_ignored_is_still_asked_about(
    checkout: Path, source: SkillSource
) -> None:
    (checkout / ".gitignore").write_text(f"{ALPHA}\n")
    git = GitAskedWhatItIgnores()

    carry_out(plan_borrowing(checkout, [source]), git)

    assert git.asked == [(checkout, (ALPHA, BETA))]


def test_link_git_would_still_not_ignore_stops_it_before_any_link_exists(
    checkout: Path, borrowing: Borrowing
) -> None:
    with pytest.raises(IgnoreFileError, match=BETA):
        carry_out(borrowing, GitAskedWhatItIgnores(exposed=[BETA]))

    assert not (checkout / ALPHA).is_symlink()
    assert not (checkout / BETA).is_symlink()


def test_patterns_written_before_it_was_stopped_are_kept(
    checkout: Path, borrowing: Borrowing
) -> None:
    with pytest.raises(IgnoreFileError):
        carry_out(borrowing, GitAskedWhatItIgnores(exposed=[BETA]))

    assert ALPHA in (checkout / ".gitignore").read_text().splitlines()


@pytest.fixture
def renaming(source: SkillSource) -> SkillSource:
    """The skill source, borrowing its ``alpha`` as ``first``."""
    (source.checkout / "alpha" / "SKILL.md").write_text("---\nname: alpha\n---\n")
    return replace(source, renames=(("alpha", "first"),))


def test_skill_is_not_renamed_when_git_would_still_not_ignore_its_link(
    checkout: Path, renaming: SkillSource
) -> None:
    exposed = GitAskedWhatItIgnores(exposed=[".agents/skills/first"])

    with pytest.raises(IgnoreFileError):
        carry_out(plan_borrowing(checkout, [renaming]), exposed)

    assert "name: alpha" in (renaming.checkout / "alpha" / "SKILL.md").read_text()


def test_skill_is_renamed_even_if_its_link_cannot_be_created(
    checkout: Path, renaming: SkillSource
) -> None:
    borrowing = plan_borrowing(checkout, [renaming])
    skills = checkout / ".agents" / "skills"
    skills.chmod(0o500)
    try:
        with pytest.raises(LinkError):
            carry_out(borrowing, GitAskedWhatItIgnores())
    finally:
        skills.chmod(0o700)

    assert "name: first" in (renaming.checkout / "alpha" / "SKILL.md").read_text()


def test_link_under_the_folder_name_outlives_a_link_that_cannot_be_created(
    checkout: Path, renaming: SkillSource
) -> None:
    skills = checkout / ".agents" / "skills"
    (skills / "alpha").symlink_to(renaming.checkout / "alpha")
    borrowing = plan_borrowing(checkout, [renaming])
    skills.chmod(0o500)
    try:
        with pytest.raises(LinkError):
            carry_out(borrowing, GitAskedWhatItIgnores())
    finally:
        skills.chmod(0o700)

    assert (skills / "alpha").is_symlink()
