"""Tests for borrowing third-party skills from their skill sources."""

import json
import shutil
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

import pytest

from borrowing.borrow_skills import run
from borrowing.checkout_readying import Surroundings
from borrowing.git_checkouts import CloneError, GitError, SwitchError
from borrowing.run import borrow_skills
from borrowing.skill_sources import SkillsEntry, SkillSource
from local_git import commit_at, run_git
from mk_ai import main

ARCHIFY_URL = "git@example.com:someone/archify.git"
POCOCK_URL = "git@example.com:someone/skills.git"
PINNED = "1" * 40
ELSEWHERE = "2" * 40
CLONE_SECONDS = 2.0


class FakeClock:
    """A clock that only moves when a test moves it."""

    def __init__(self) -> None:
        """Start at an arbitrary time."""
        self.now = 100.0

    def __call__(self) -> float:
        """Return the time the clock stands at, in seconds."""
        return self.now


class FakeGit:
    """An in-memory stand-in for git that builds a checkout's folders on clone."""

    def __init__(
        self, clock: FakeClock, repositories: dict[str, tuple[str, ...]]
    ) -> None:
        """Know ``repositories``: each URL with the skill folders it holds."""
        self._clock = clock
        self.repositories = repositories
        self.origins: dict[Path, str] = {}
        self.clones: list[tuple[str, str, Path]] = []
        self.tips: dict[str, str] = {}
        self.commits: dict[Path, str] = {}
        self.switches: list[tuple[Path, str]] = []
        self.skills_at: dict[str, tuple[str, ...]] = {}
        self.cannot_switch = False
        self.exposed: set[str] = set()
        self.cannot_say_what_is_ignored = False
        self.cannot_be_run = False
        self.committed: dict[Path, str] = {}
        self.restores: list[tuple[Path, tuple[str, ...]]] = []
        self.restores_when_switched: list[tuple[Path, tuple[str, ...]]] = []
        self.cannot_restore = False

    def origin_of(self, checkout: Path) -> str | None:
        """Return the repository ``checkout`` was recorded as cloned from."""
        if self.cannot_be_run:
            raise GitError("git could not be run: no such file")
        return self.origins.get(checkout)

    def clone(self, repository: str, branch: str, checkout: Path) -> None:
        """Create the skill folders of ``repository``, taking ``CLONE_SECONDS``."""
        self._clock.now += CLONE_SECONDS
        if repository not in self.repositories:
            raise CloneError(f"repository {repository} not found")
        for skill in self.repositories[repository]:
            add_skill(checkout / skill)
        self.origins[checkout] = repository
        self.commits[checkout] = self.tips.get(repository, PINNED)
        self.clones.append((repository, branch, checkout))

    def commit_of(self, checkout: Path) -> str:
        """Return the commit ``checkout`` is at: the pinned one unless told."""
        if self.cannot_be_run:
            raise GitError("git could not be run: no such file")
        return self.commits.get(checkout, PINNED)

    def switch_to(self, checkout: Path, commit: str) -> None:
        """Put ``checkout`` at ``commit``, adding the skills that commit holds."""
        if self.cannot_switch:
            raise SwitchError("git switch exited with status 1")
        for skill in self.skills_at.get(commit, ()):
            add_skill(checkout / skill)
        self.commits[checkout] = commit
        self.switches.append((checkout, commit))
        self.restores_when_switched = list(self.restores)

    def restore(self, checkout: Path, paths: Sequence[str]) -> None:
        """Put each of ``paths`` back as a test said its commit holds it."""
        if self.cannot_restore:
            raise GitError("git restore exited with status 1")
        for path in paths:
            file = checkout / path
            if file in self.committed:
                file.write_text(self.committed[file])
        self.restores.append((checkout, tuple(paths)))

    def unignored(self, checkout: Path, paths: Sequence[str]) -> tuple[str, ...]:
        """Return the ``paths`` a test said git would not ignore."""
        if self.cannot_say_what_is_ignored:
            raise GitError("git check-ignore exited with status 128")
        return tuple(path for path in paths if path in self.exposed)


@contextmanager
def locked(folder: Path, mode: int) -> Iterator[None]:
    """Take permissions away from ``folder`` for as long as the block runs."""
    before = folder.stat().st_mode
    folder.chmod(mode)
    try:
        yield
    finally:
        folder.chmod(before)


def add_skill(folder: Path, skill_file: str = "SKILL.md") -> None:
    """Create ``folder`` as a skill folder holding ``skill_file``."""
    folder.mkdir(parents=True)
    (folder / skill_file).write_text(f"# {folder.name}\n")


def name_skill(folder: Path, name: str, skill_file: str = "SKILL.md") -> Path:
    """Give the skill in ``folder`` a skill file that names it ``name``."""
    file = folder / skill_file
    file.write_text(f"---\nname: {name}\ndescription: A skill.\n---\n\n# Skill\n")
    return file


def source(
    home: Path,
    name: str,
    repository: str,
    *skills: str,
    branch: str = "main",
    commit: str = PINNED,
    exceptions: tuple[str, ...] = (),
    renames: tuple[tuple[str, str], ...] = (),
) -> SkillSource:
    """Build a skill source whose checkout sits under ``home``."""
    return SkillSource(
        name=name,
        repository=repository,
        branch=branch,
        commit=commit,
        checkout=home / "foss" / name,
        skills=tuple(SkillsEntry.parse(written) for written in skills),
        exceptions=exceptions,
        renames=renames,
    )


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """A fake primary checkout holding one skill of its own."""
    root = tmp_path / "checkout"
    add_skill(root / ".agents" / "skills" / "mk-pr")
    (root / ".git").mkdir()
    return root


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """An empty fake home folder."""
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


@pytest.fixture
def clock() -> FakeClock:
    """A clock that stands still until a clone moves it."""
    return FakeClock()


@pytest.fixture
def git(clock: FakeClock) -> FakeGit:
    """A fake git that knows two repositories."""
    return FakeGit(
        clock,
        {
            ARCHIFY_URL: ("archify",),
            POCOCK_URL: ("skills/engineering/tdd", "skills/engineering/triage"),
        },
    )


@pytest.fixture
def archify(home: Path) -> SkillSource:
    """A skill source that names its one skill folder outright."""
    return source(home, "archify", ARCHIFY_URL, "archify")


@pytest.fixture
def pocock(home: Path) -> SkillSource:
    """A skill source that offers every skill folder inside one folder."""
    return source(home, "matt-pocock", POCOCK_URL, "skills/engineering/*")


class Borrowing:
    """Runs borrowing against one fake checkout, collecting what it reports."""

    def __init__(self, checkout: Path, git: FakeGit, clock: FakeClock) -> None:
        """Borrow into ``checkout`` with a fake git and a fake clock."""
        self.checkout = checkout
        self.git = git
        self.clock = clock
        self.reported: list[str] = []
        self.lines: list[str] = []

    def _report(self, line: str) -> None:
        """Keep a line of progress, which is also a line of the run."""
        self.reported.append(line)
        self.lines.append(line)

    def __call__(self, *sources: SkillSource, dry_run: bool = False) -> int:
        """Borrow from ``sources`` and return the exit code of the run.

        ``reported`` then holds the progress that was reported while it ran,
        and ``lines`` everything the run had to say, in order.
        """
        self.reported.clear()
        self.lines.clear()
        result = borrow_skills(
            self.checkout,
            sources,
            Surroundings(git=self.git, clock=self.clock, report=self._report),
            dry_run=dry_run,
        )
        self.lines.extend(result.lines)
        return result.exit_code

    def already_cloned(self, source: SkillSource, *skills: str) -> None:
        """Give ``source`` a checkout cloned earlier, holding ``skills``."""
        source.checkout.mkdir(parents=True)
        for skill in skills:
            add_skill(source.checkout / skill)
        self.git.origins[source.checkout] = source.repository

    def skill(self, name: str) -> Path:
        """The path a borrowed skill named ``name`` is linked at."""
        return self.checkout / ".agents" / "skills" / name

    def borrowed(self) -> list[str]:
        """The names of the skills that are linked into the checkout."""
        skills = self.checkout / ".agents" / "skills"
        return sorted(path.name for path in skills.iterdir() if path.is_symlink())

    def ignore_file(self) -> Path:
        """The path of the checkout's ignore file."""
        return self.checkout / ".gitignore"


@pytest.fixture
def borrow(checkout: Path, git: FakeGit, clock: FakeClock) -> Borrowing:
    """Borrowing into the fake checkout, with the fake git and clock."""
    return Borrowing(checkout, git, clock)


class TestBorrowing:
    """Borrowing skills into a checkout that has borrowed nothing yet."""

    def test_missing_checkout_is_cloned_from_its_repository_and_branch(
        self, borrow: Borrowing, home: Path
    ) -> None:
        develop = source(home, "archify", ARCHIFY_URL, "archify", branch="develop")

        exit_code = borrow(develop)

        assert exit_code == 0
        assert borrow.git.clones == [(ARCHIFY_URL, "develop", develop.checkout)]

    def test_named_skill_folder_is_linked_to_the_source_checkout(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow(archify)

        link = borrow.skill("archify")
        assert link.is_symlink()
        assert link.readlink() == archify.checkout / "archify"
        assert (link / "SKILL.md").read_text() == "# archify\n"

    def test_pattern_links_every_skill_folder_it_matches(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        borrow(pocock)

        assert borrow.borrowed() == ["tdd", "triage"]

    def test_pattern_skips_what_is_not_a_skill_folder(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        engineering = pocock.checkout / "skills" / "engineering"
        borrow.already_cloned(pocock, "skills/engineering/tdd")
        (engineering / "README.md").write_text("# Engineering\n")
        (engineering / "notes").mkdir()

        borrow(pocock)

        assert borrow.borrowed() == ["tdd"]

    def test_pattern_links_a_disabled_skill_so_it_can_be_enabled_later(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        engineering = pocock.checkout / "skills" / "engineering"
        borrow.already_cloned(pocock)
        add_skill(engineering / "pr", skill_file="SKILL_DISABLED.md")

        borrow(pocock)

        assert borrow.borrowed() == ["pr"]

    def test_pattern_for_the_checkout_root_links_its_skill_folders(
        self, borrow: Borrowing, home: Path
    ) -> None:
        rooted = source(home, "archify", ARCHIFY_URL, "*")

        borrow(rooted)

        assert borrow.borrowed() == ["archify"]

    def test_every_source_is_borrowed_in_one_run(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        exit_code = borrow(archify, pocock)

        assert exit_code == 0
        assert borrow.borrowed() == ["archify", "tdd", "triage"]

    def test_existing_checkout_of_the_repository_is_not_cloned_again(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")

        exit_code = borrow(archify)

        assert exit_code == 0
        assert borrow.git.clones == []
        assert borrow.borrowed() == ["archify"]

    def test_borrowing_again_changes_nothing(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        borrow(archify, pocock)
        ignored = borrow.ignore_file().read_text()

        exit_code = borrow(archify, pocock)

        assert exit_code == 0
        assert len(borrow.git.clones) == 2
        assert borrow.borrowed() == ["archify", "tdd", "triage"]
        assert borrow.ignore_file().read_text() == ignored

    def test_no_sources_is_a_successful_run_that_borrows_nothing(
        self, borrow: Borrowing
    ) -> None:
        exit_code = borrow()

        assert exit_code == 0
        assert borrow.borrowed() == []
        assert not borrow.ignore_file().exists()


class TestPinning:
    """Putting each skill source's checkout at the commit its manifest entry pins."""

    def test_new_clone_at_another_commit_is_switched_to_the_pinned_one(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.git.tips[ARCHIFY_URL] = ELSEWHERE

        exit_code = borrow(archify)

        assert exit_code == 0
        assert borrow.git.switches == [(archify.checkout, PINNED)]

    def test_new_clone_already_at_the_pinned_commit_is_not_switched(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow(archify)

        assert borrow.git.switches == []

    def test_checkout_cloned_earlier_at_another_commit_is_switched(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.commits[archify.checkout] = ELSEWHERE

        exit_code = borrow(archify)

        assert exit_code == 0
        assert borrow.git.switches == [(archify.checkout, PINNED)]

    def test_checkout_cloned_earlier_at_the_pinned_commit_is_left_alone(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")

        borrow(archify)

        assert borrow.git.switches == []

    def test_skills_are_linked_as_the_pinned_commit_holds_them(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        borrow.already_cloned(pocock, "skills/engineering/tdd")
        borrow.git.commits[pocock.checkout] = ELSEWHERE
        borrow.git.skills_at[PINNED] = ("skills/engineering/triage",)

        borrow(pocock)

        assert borrow.borrowed() == ["tdd", "triage"]

    def test_skill_only_the_pinned_commit_holds_is_not_reported_missing(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify)
        borrow.git.commits[archify.checkout] = ELSEWHERE
        borrow.git.skills_at[PINNED] = ("archify",)

        exit_code = borrow(archify)

        assert exit_code == 0
        assert borrow.borrowed() == ["archify"]

    def test_reports_the_switch_of_a_checkout_cloned_earlier(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.commits[archify.checkout] = ELSEWHERE

        borrow(archify)

        assert f"[1/1] archify: switched {archify.checkout} to {PINNED}" in borrow.lines

    def test_reports_the_switch_of_a_new_clone_after_its_clone(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.git.tips[ARCHIFY_URL] = ELSEWHERE

        borrow(archify)

        assert borrow.reported[-2:] == [
            "[1/1] archify: cloned in 2.0s",
            f"[1/1] archify: switched {archify.checkout} to {PINNED}",
        ]

    def test_conflict_known_before_the_switch_stops_the_run_unswitched(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.commits[archify.checkout] = ELSEWHERE
        borrow.skill("archify").mkdir()

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.git.switches == []

    def test_switch_that_fails_stops_the_run_before_any_link(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.commits[archify.checkout] = ELSEWHERE
        borrow.git.cannot_switch = True

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert not borrow.ignore_file().exists()
        assert (
            f"[1/1] archify: could not switch {archify.checkout} to {PINNED}: "
            "git switch exited with status 1"
        ) in borrow.lines

    def test_dry_run_reports_the_switch_without_making_it(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.commits[archify.checkout] = ELSEWHERE

        exit_code = borrow(archify, dry_run=True)

        assert exit_code == 0
        assert borrow.git.switches == []
        assert (
            f"[1/1] archify: would switch {archify.checkout} to {PINNED}"
            in borrow.lines
        )

    def test_dry_run_links_nothing_from_a_checkout_it_would_switch(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.commits[archify.checkout] = ELSEWHERE

        borrow(archify, dry_run=True)

        assert (
            f"would link: 'archify' from {archify.checkout} once switched"
            in borrow.lines
        )
        assert not any(str(borrow.skill("archify")) in line for line in borrow.lines)


class TestLeavingSkillsOut:
    """Skills a skill source offers but its entry says to leave out."""

    def test_skill_left_out_is_not_linked(self, borrow: Borrowing, home: Path) -> None:
        pocock = source(
            home, "matt-pocock", POCOCK_URL, "skills/engineering/*", exceptions=("tdd",)
        )

        exit_code = borrow(pocock)

        assert exit_code == 0
        assert borrow.borrowed() == ["triage"]

    def test_leaving_one_out_lets_two_sources_hold_a_skill_of_the_same_name(
        self, borrow: Borrowing, pocock: SkillSource, home: Path
    ) -> None:
        url = "git@example.com:someone/pstack.git"
        borrow.git.repositories[url] = ("pstack/skills/tdd", "pstack/skills/why")
        pstack = source(home, "pstack", url, "pstack/skills/*", exceptions=("tdd",))

        exit_code = borrow(pocock, pstack)

        engineering = pocock.checkout / "skills" / "engineering"
        assert exit_code == 0
        assert borrow.borrowed() == ["tdd", "triage", "why"]
        assert borrow.skill("tdd").readlink() == engineering / "tdd"

    def test_reports_the_full_path_of_each_skill_left_out(
        self, borrow: Borrowing, home: Path
    ) -> None:
        pocock = source(
            home, "matt-pocock", POCOCK_URL, "skills/engineering/*", exceptions=("tdd",)
        )

        borrow(pocock)

        left_out = pocock.checkout / "skills" / "engineering" / "tdd"
        assert f"left out: {left_out} (an exception of matt-pocock)" in borrow.lines

    def test_skill_left_out_is_not_added_to_the_ignore_file(
        self, borrow: Borrowing, home: Path
    ) -> None:
        pocock = source(
            home, "matt-pocock", POCOCK_URL, "skills/engineering/*", exceptions=("tdd",)
        )

        borrow(pocock)

        ignored = borrow.ignore_file().read_text().splitlines()
        assert ".agents/skills/triage" in ignored
        assert ".agents/skills/tdd" not in ignored

    def test_exception_that_names_no_skill_changes_nothing(
        self, borrow: Borrowing, home: Path
    ) -> None:
        pocock = source(
            home,
            "matt-pocock",
            POCOCK_URL,
            "skills/engineering/*",
            exceptions=("gone",),
        )

        exit_code = borrow(pocock)

        assert exit_code == 0
        assert borrow.borrowed() == ["tdd", "triage"]
        assert not any(line.startswith("left out:") for line in borrow.lines)

    def test_exception_that_names_no_skill_is_reported(
        self, borrow: Borrowing, home: Path
    ) -> None:
        pocock = source(
            home,
            "matt-pocock",
            POCOCK_URL,
            "skills/engineering/*",
            exceptions=("tdd", "gone"),
        )

        borrow(pocock)

        unused = [line for line in borrow.lines if line.startswith("nothing to leave")]
        assert unused == [
            "nothing to leave out: matt-pocock has no skill folder named 'gone'"
        ]

    def test_exception_of_a_source_not_cloned_yet_is_not_reported_as_unused(
        self, borrow: Borrowing, home: Path
    ) -> None:
        pocock = source(
            home, "matt-pocock", POCOCK_URL, "skills/engineering/*", exceptions=("tdd",)
        )

        borrow(pocock, dry_run=True)

        assert not any(line.startswith("nothing to leave") for line in borrow.lines)

    def test_skill_left_out_is_reported_once_when_two_entries_match_it(
        self, borrow: Borrowing, home: Path
    ) -> None:
        pocock = source(
            home,
            "matt-pocock",
            POCOCK_URL,
            "skills/engineering/*",
            "skills/engineering/tdd",
            exceptions=("tdd",),
        )

        borrow(pocock)

        left_out = [line for line in borrow.lines if line.startswith("left out:")]
        assert len(left_out) == 1

    def test_leaving_out_every_match_is_not_reported_as_missing(
        self, borrow: Borrowing, home: Path
    ) -> None:
        pocock = source(
            home,
            "matt-pocock",
            POCOCK_URL,
            "skills/engineering/*",
            exceptions=("tdd", "triage"),
        )

        exit_code = borrow(pocock)

        assert exit_code == 0
        assert borrow.borrowed() == []


class TestRenaming:
    """Borrowing a skill under another name than its folder's."""

    @pytest.fixture
    def renaming(self, home: Path) -> SkillSource:
        """A skill source that borrows its ``tdd`` as ``pocock-tdd``."""
        return source(
            home,
            "matt-pocock",
            POCOCK_URL,
            "skills/engineering/*",
            renames=(("tdd", "pocock-tdd"),),
        )

    @pytest.fixture
    def skill_file(self, borrow: Borrowing, renaming: SkillSource) -> Path:
        """The skill file of ``tdd`` in a checkout cloned earlier, naming it tdd."""
        borrow.already_cloned(
            renaming, "skills/engineering/tdd", "skills/engineering/triage"
        )
        return name_skill(renaming.checkout / "skills" / "engineering" / "tdd", "tdd")

    def test_renamed_skill_is_linked_under_its_new_name(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        exit_code = borrow(renaming)

        assert exit_code == 0
        assert borrow.borrowed() == ["pocock-tdd", "triage"]
        assert borrow.skill("pocock-tdd").readlink() == skill_file.parent

    def test_skill_file_names_the_skill_by_its_new_name(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow(renaming)

        assert skill_file.read_text() == (
            "---\nname: pocock-tdd\ndescription: A skill.\n---\n\n# Skill\n"
        )

    def test_skill_that_is_not_renamed_keeps_its_skill_file(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        triage = name_skill(skill_file.parent.parent / "triage", "triage")
        before = triage.read_text()

        borrow(renaming)

        assert triage.read_text() == before

    def test_line_endings_of_the_skill_file_are_kept(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        skill_file.write_bytes(b"---\r\nname: tdd\r\n---\r\n")

        borrow(renaming)

        assert skill_file.read_bytes() == b"---\r\nname: pocock-tdd\r\n---\r\n"

    def test_disabled_skill_is_renamed_in_its_disabled_skill_file(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        disabled = skill_file.rename(skill_file.with_name("SKILL_DISABLED.md"))

        borrow(renaming)

        assert "name: pocock-tdd\n" in disabled.read_text()

    def test_new_name_is_what_the_ignore_file_ignores(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow(renaming)

        ignored = borrow.ignore_file().read_text().splitlines()
        assert ".agents/skills/pocock-tdd" in ignored
        assert ".agents/skills/tdd" not in ignored

    def test_link_under_the_folder_name_is_removed(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow.skill("tdd").symlink_to(skill_file.parent)

        exit_code = borrow(renaming)

        assert exit_code == 0
        assert borrow.borrowed() == ["pocock-tdd", "triage"]
        assert f"unlinked: {borrow.skill('tdd')} (now pocock-tdd)" in borrow.lines

    def test_link_under_the_folder_name_that_leads_elsewhere_is_left_alone(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path, home: Path
    ) -> None:
        add_skill(home / "mine" / "tdd")
        borrow.skill("tdd").symlink_to(home / "mine" / "tdd")

        borrow(renaming)

        assert borrow.skill("tdd").readlink() == home / "mine" / "tdd"

    def test_renaming_lets_two_sources_hold_a_skill_of_the_same_name(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path, home: Path
    ) -> None:
        other = source(home, "pstack", ARCHIFY_URL, "tdd")
        borrow.already_cloned(other, "tdd")

        exit_code = borrow(renaming, other)

        assert exit_code == 0
        assert borrow.skill("tdd").readlink() == other.checkout / "tdd"
        assert borrow.skill("pocock-tdd").readlink() == skill_file.parent

    def test_named_skill_is_checked_under_its_new_name_before_its_clone(
        self, borrow: Borrowing, home: Path
    ) -> None:
        renamed = source(
            home, "archify", ARCHIFY_URL, "archify", renames=(("archify", "mk-pr"),)
        )

        exit_code = borrow(renamed)

        assert exit_code == 1
        assert borrow.git.clones == []

    def test_reports_each_skill_it_renames(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow(renaming)

        assert f"renamed: {skill_file} now names pocock-tdd" in borrow.lines

    def test_borrowing_again_reports_the_skill_as_already_renamed(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow(renaming)
        renamed = skill_file.read_text()

        exit_code = borrow(renaming)

        assert exit_code == 0
        assert skill_file.read_text() == renamed
        assert f"already renamed: {skill_file} now names pocock-tdd" in borrow.lines

    def test_skill_file_that_names_no_skill_stops_the_run_before_any_link(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        skill_file.write_text("# tdd\n")

        exit_code = borrow(renaming)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert not borrow.ignore_file().exists()
        assert any(
            f"{skill_file} has no 'name:' line to change" in line
            for line in borrow.lines
        )

    def test_name_outside_the_front_matter_is_not_taken_for_the_skills_name(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        skill_file.write_text("---\ndescription: A skill.\n---\nname: tdd\n")

        exit_code = borrow(renaming)

        assert exit_code == 1
        assert skill_file.read_text().endswith("name: tdd\n")

    def test_skill_file_that_cannot_be_written_stops_the_run_before_any_link(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        skill_file.chmod(0o400)

        exit_code = borrow(renaming)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(f"{skill_file} cannot be written" in line for line in borrow.lines)

    def test_rename_that_names_no_skill_is_reported(
        self, borrow: Borrowing, home: Path
    ) -> None:
        misspelt = source(
            home, "archify", ARCHIFY_URL, "archify", renames=(("archfy", "diagrams"),)
        )

        exit_code = borrow(misspelt)

        assert exit_code == 0
        assert borrow.borrowed() == ["archify"]
        assert (
            "nothing to rename: archify has no skill folder named 'archfy'"
            in borrow.lines
        )

    def test_dry_run_reports_the_rename_without_making_it(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow.skill("tdd").symlink_to(skill_file.parent)
        before = skill_file.read_text()

        exit_code = borrow(renaming, dry_run=True)

        assert exit_code == 0
        assert skill_file.read_text() == before
        assert borrow.borrowed() == ["tdd"]
        assert f"would rename: {skill_file} now names pocock-tdd" in borrow.lines
        assert f"would unlink: {borrow.skill('tdd')} (now pocock-tdd)" in borrow.lines

    def test_renamed_skill_file_is_restored_before_its_checkout_is_switched(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow.git.commits[renaming.checkout] = ELSEWHERE

        borrow(renaming)

        restored = (renaming.checkout, ("skills/engineering/tdd/SKILL.md",))
        assert borrow.git.restores_when_switched == [restored]

    def test_skill_is_renamed_again_after_its_checkout_is_switched(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow.git.committed[skill_file] = skill_file.read_text()
        borrow(renaming)
        borrow.git.commits[renaming.checkout] = ELSEWHERE

        exit_code = borrow(renaming)

        assert exit_code == 0
        assert borrow.git.restores != []
        assert "name: pocock-tdd\n" in skill_file.read_text()

    def test_source_that_renames_nothing_restores_nothing_before_a_switch(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.commits[archify.checkout] = ELSEWHERE

        borrow(archify)

        assert borrow.git.restores == []

    def test_skill_file_that_cannot_be_restored_stops_the_run_unswitched(
        self, borrow: Borrowing, renaming: SkillSource, skill_file: Path
    ) -> None:
        borrow.git.commits[renaming.checkout] = ELSEWHERE
        borrow.git.cannot_restore = True

        exit_code = borrow(renaming)

        assert exit_code == 1
        assert borrow.git.switches == []
        assert borrow.borrowed() == []


class TestReporting:
    """What a run prints while it works and when it finishes."""

    def test_reports_the_full_paths_of_each_link_and_its_source(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow(archify)

        link = borrow.skill("archify")
        assert f"linked: {link} -> {archify.checkout / 'archify'}" in borrow.lines

    def test_reports_links_already_in_place(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow(archify)

        borrow(archify)

        link = borrow.skill("archify")
        assert (
            f"already linked: {link} -> {archify.checkout / 'archify'}" in borrow.lines
        )

    def test_counts_each_source_as_a_step_before_cloning_it(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        borrow(archify, pocock)

        assert borrow.lines[0] == (
            f"[1/2] archify: cloning {ARCHIFY_URL} into {archify.checkout}"
        )
        assert (
            f"[2/2] matt-pocock: cloning {POCOCK_URL} into {pocock.checkout}"
            in borrow.lines
        )

    def test_reports_how_long_each_clone_took(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow(archify)

        assert "[1/1] archify: cloned in 2.0s" in borrow.lines

    def test_reports_a_checkout_that_was_already_cloned(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")

        borrow(archify)

        assert f"[1/1] archify: already cloned at {archify.checkout}" in borrow.lines

    def test_reports_the_total_elapsed_time_last_but_one(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        borrow(archify, pocock)

        assert borrow.lines[-2] == "Borrowed 3 skills from 2 skill sources in 4.0s."

    def test_ends_by_pointing_at_linking(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow(archify)

        assert "scripts/mk_ai.py link" in borrow.lines[-1]


class TestIgnoring:
    """Keeping borrowed skills out of git."""

    def test_each_link_is_added_to_the_ignore_file(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        borrow(pocock)

        ignored = borrow.ignore_file().read_text().splitlines()
        assert ".agents/skills/tdd" in ignored
        assert ".agents/skills/triage" in ignored

    def test_reports_each_path_it_ignores(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow(archify)

        assert (
            f"ignored: .agents/skills/archify in {borrow.ignore_file()}" in borrow.lines
        )

    def test_ignore_file_that_cannot_be_read_stops_the_run_before_any_link(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().write_bytes(b"\xff\xfe not text")

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(str(borrow.ignore_file()) in line for line in borrow.lines)

    def test_ignore_file_that_cannot_be_written_stops_the_run_before_any_link(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().write_text(".venv/\n")
        borrow.ignore_file().chmod(0o444)

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert borrow.ignore_file().read_text() == ".venv/\n"
        assert any(str(borrow.ignore_file()) in line for line in borrow.lines)

    def test_folder_where_the_ignore_file_belongs_stops_the_run_before_any_link(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().mkdir()

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(str(borrow.ignore_file()) in line for line in borrow.lines)

    def test_rule_that_stops_ignoring_a_link_stops_the_run_before_any_link(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().write_text(
            "# Locally symlinked third-party skills\n"
            ".agents/skills/tdd\n"
            "\n"
            "!.agents/skills/archify\n"
        )

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any("!.agents/skills/archify" in line for line in borrow.lines)

    def test_rule_above_where_a_link_gets_ignored_does_not_stop_the_run(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().write_text("!.agents/skills/archify\n")

        exit_code = borrow(archify)

        assert exit_code == 0
        assert borrow.borrowed() == ["archify"]
        assert borrow.ignore_file().read_text().endswith(".agents/skills/archify\n")

    def test_link_that_git_would_still_not_ignore_stops_the_run_before_any_link(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        borrow.git.exposed.add(".agents/skills/tdd")

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(
            "git" in line and ".agents/skills/tdd" in line for line in borrow.lines
        )
        assert ".agents/skills/tdd\n" in borrow.ignore_file().read_text()

    def test_git_that_cannot_say_what_it_ignores_stops_the_run_before_any_link(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.git.cannot_say_what_is_ignored = True

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any("status 128" in line for line in borrow.lines)

    def test_dry_run_reports_an_ignore_file_that_cannot_be_read(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.ignore_file().mkdir()

        assert borrow(archify, dry_run=True) == 1

    def test_existing_ignore_rules_are_kept(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().write_text(".venv/\n*.log\n")

        borrow(archify)

        assert borrow.ignore_file().read_text().startswith(".venv/\n*.log\n")


class TestRefusing:
    """Runs that must change nothing."""

    def test_folder_that_is_not_a_checkout_blocks_every_source(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        pocock.checkout.mkdir(parents=True)

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert borrow.git.clones == []
        assert borrow.borrowed() == []
        assert any(
            line.startswith("conflict:") and str(pocock.checkout) in line
            for line in borrow.lines
        )

    def test_blocked_checkout_does_not_hide_a_conflict_of_another_source(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        pocock.checkout.mkdir(parents=True)
        borrow.already_cloned(archify, "archify")
        borrow.skill("archify").mkdir(parents=True)

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert any(
            line.startswith("conflict:") and str(pocock.checkout) in line
            for line in borrow.lines
        )
        assert f"conflict: {borrow.skill('archify')} is a directory" in borrow.lines

    def test_blocked_checkout_does_not_hide_a_missing_skill_of_another_source(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        pocock.checkout.mkdir(parents=True)
        borrow.already_cloned(archify)

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert any(
            line.startswith("conflict:") and str(pocock.checkout) in line
            for line in borrow.lines
        )
        assert any(line.startswith("missing: archify") for line in borrow.lines)

    def test_ignore_file_that_cannot_be_used_does_not_hide_a_conflict(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().write_bytes(b"\xff\xfe not text")
        borrow.skill("archify").mkdir(parents=True)

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.git.clones == []
        assert f"conflict: {borrow.skill('archify')} is a directory" in borrow.lines
        assert any(str(borrow.ignore_file()) in line for line in borrow.lines)

    def test_blocked_checkout_does_not_hide_an_ignore_file_that_cannot_be_used(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        pocock.checkout.mkdir(parents=True)
        borrow.ignore_file().mkdir()

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert any(
            line.startswith("conflict:") and str(pocock.checkout) in line
            for line in borrow.lines
        )
        assert any(str(borrow.ignore_file()) in line for line in borrow.lines)

    def test_checkout_of_another_repository_is_a_conflict(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = "git@example.com:other/fork.git"

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any("git@example.com:other/fork.git" in line for line in borrow.lines)

    def test_file_where_the_checkout_belongs_is_a_conflict(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        archify.checkout.parent.mkdir(parents=True)
        archify.checkout.write_text("not a folder\n")

        assert borrow(archify) == 1
        assert borrow.git.clones == []

    def test_conflict_that_two_sources_share_is_listed_once(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        twin = SkillSource(
            name="twin",
            repository=POCOCK_URL,
            branch="main",
            commit=PINNED,
            checkout=archify.checkout,
            skills=archify.skills,
        )
        archify.checkout.parent.mkdir(parents=True)
        archify.checkout.write_text("not a folder\n")

        borrow(archify, twin)

        conflict = f"conflict: {archify.checkout} is not a folder"
        assert borrow.lines.count(conflict) == 1

    def test_repository_skill_of_the_same_name_is_never_replaced(
        self, borrow: Borrowing, home: Path
    ) -> None:
        clashing = source(home, "clash", ARCHIFY_URL, "archify")
        add_skill(borrow.skill("archify"))

        exit_code = borrow(clashing)

        assert exit_code == 1
        assert not borrow.skill("archify").is_symlink()
        assert not borrow.ignore_file().exists()

    def test_one_conflict_stops_every_link_from_being_created(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        add_skill(borrow.skill("tdd"))

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert borrow.borrowed() == []

    def test_link_to_somewhere_else_is_a_conflict(
        self, borrow: Borrowing, archify: SkillSource, tmp_path: Path
    ) -> None:
        elsewhere = tmp_path / "elsewhere"
        add_skill(elsewhere)
        borrow.skill("archify").symlink_to(elsewhere)

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.skill("archify").readlink() == elsewhere

    def test_two_sources_offering_one_skill_name_is_a_conflict(
        self, borrow: Borrowing, archify: SkillSource, home: Path
    ) -> None:
        twin = source(home, "twin", ARCHIFY_URL, "archify")

        exit_code = borrow(archify, twin)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(
            str(archify.checkout / "archify") in line
            and str(twin.checkout / "archify") in line
            for line in borrow.lines
        )

    @pytest.mark.parametrize("skills", ["missing", "missing/*", "skills/*"])
    def test_skills_entry_that_matches_no_skill_folder_links_nothing(
        self, borrow: Borrowing, archify: SkillSource, home: Path, skills: str
    ) -> None:
        empty = source(home, "matt-pocock", POCOCK_URL, skills)

        exit_code = borrow(archify, empty)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(
            line.startswith("missing:") and f"'{skills}'" in line
            for line in borrow.lines
        )

    def test_conflict_with_a_cloned_source_is_found_before_another_is_cloned(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        add_skill(borrow.skill("archify"))

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert borrow.git.clones == []
        assert not pocock.checkout.exists()

    def test_conflict_with_a_named_skill_is_found_before_its_source_is_cloned(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        add_skill(borrow.skill("archify"))

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.git.clones == []
        assert f"conflict: {borrow.skill('archify')} is a directory" in borrow.lines

    def test_two_sources_naming_one_skill_are_refused_before_either_is_cloned(
        self, borrow: Borrowing, archify: SkillSource, home: Path
    ) -> None:
        twin = source(home, "twin", ARCHIFY_URL, "archify")

        exit_code = borrow(archify, twin)

        assert exit_code == 1
        assert borrow.git.clones == []

    def test_missing_skill_of_a_cloned_source_is_found_before_another_is_cloned(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        borrow.already_cloned(archify)

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert borrow.git.clones == []
        assert any(line.startswith("missing:") for line in borrow.lines)

    def test_named_skill_left_out_is_no_conflict_before_its_source_is_cloned(
        self, borrow: Borrowing, home: Path
    ) -> None:
        left_out = source(
            home, "archify", ARCHIFY_URL, "archify", exceptions=("archify",)
        )
        add_skill(borrow.skill("archify"))

        exit_code = borrow(left_out)

        assert exit_code == 0
        assert borrow.borrowed() == []

    def test_pattern_of_a_source_not_cloned_yet_is_checked_once_it_is_cloned(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        add_skill(borrow.skill("tdd"))

        exit_code = borrow(pocock)

        assert exit_code == 1
        assert len(borrow.git.clones) == 1
        assert borrow.borrowed() == []

    def test_missing_skill_does_not_hide_a_conflict(
        self, borrow: Borrowing, home: Path
    ) -> None:
        both = source(home, "archify", ARCHIFY_URL, "archify", "gone")
        borrow.already_cloned(both, "archify")
        add_skill(borrow.skill("archify"))

        exit_code = borrow(both)

        assert exit_code == 1
        assert any(
            line.startswith("missing:") and "'gone'" in line for line in borrow.lines
        )
        assert f"conflict: {borrow.skill('archify')} is a directory" in borrow.lines

    def test_failed_clone_links_nothing_and_says_why(
        self, borrow: Borrowing, archify: SkillSource, home: Path
    ) -> None:
        gone = source(home, "gone", "git@example.com:nobody/gone.git", "skill")

        exit_code = borrow(archify, gone)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(
            line.startswith("[2/2] gone: clone failed after 2.0s")
            and "not found" in line
            for line in borrow.lines
        )

    def test_failed_clone_is_explained_by_the_refusal_not_as_progress(
        self, borrow: Borrowing, home: Path
    ) -> None:
        gone = source(home, "gone", "git@example.com:nobody/gone.git", "skill")

        borrow(gone)

        assert borrow.reported == [
            f"[1/1] gone: cloning {gone.repository} into {gone.checkout}"
        ]
        assert any("clone failed" in line for line in borrow.lines)

    def test_conflict_is_explained_by_the_refusal_not_as_progress(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.skill("archify").mkdir(parents=True)

        borrow(archify)

        assert borrow.reported == []
        assert any(line.startswith("conflict:") for line in borrow.lines)

    def test_run_after_a_failed_clone_keeps_the_checkouts_already_cloned(
        self, borrow: Borrowing, archify: SkillSource, home: Path
    ) -> None:
        gone = source(home, "gone", "git@example.com:nobody/gone.git", "skill")
        borrow(archify, gone)

        exit_code = borrow(archify)

        assert exit_code == 0
        assert len(borrow.git.clones) == 1
        assert borrow.borrowed() == ["archify"]


class TestStoppingPartWay:
    """A run that cannot go on says why, and never ends in a traceback."""

    def test_skills_folder_that_cannot_be_written_stops_the_run(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        skills = borrow.skill("archify").parent

        with locked(skills, 0o555):
            exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any(str(borrow.skill("archify")) in line for line in borrow.lines)

    def test_patterns_stay_when_a_link_cannot_be_created(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        skills = borrow.skill("archify").parent

        with locked(skills, 0o555):
            borrow(archify)

        assert ".agents/skills/archify\n" in borrow.ignore_file().read_text()
        assert any(".gitignore" in line for line in borrow.lines)

    def test_run_after_the_skills_folder_can_be_written_finishes_the_job(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        skills = borrow.skill("archify").parent
        with locked(skills, 0o555):
            borrow(archify)

        exit_code = borrow(archify)

        assert exit_code == 0
        assert borrow.borrowed() == ["archify"]

    def test_checkout_that_cannot_be_searched_stops_the_run_before_any_clone(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        engineering = pocock.checkout / "skills" / "engineering"
        borrow.already_cloned(pocock, "skills/engineering/tdd")

        with locked(engineering, 0o000):
            exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert borrow.git.clones == []
        assert any(str(engineering) in line for line in borrow.lines)

    def test_git_that_cannot_be_run_stops_the_run_before_any_clone(
        self, borrow: Borrowing, archify: SkillSource, pocock: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.git.cannot_be_run = True

        exit_code = borrow(archify, pocock)

        assert exit_code == 1
        assert borrow.git.clones == []
        assert any("git could not be run" in line for line in borrow.lines)

    def test_dry_run_also_stops_at_a_checkout_that_cannot_be_searched(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        engineering = pocock.checkout / "skills" / "engineering"
        borrow.already_cloned(pocock, "skills/engineering/tdd")

        with locked(engineering, 0o000):
            exit_code = borrow(pocock, dry_run=True)

        assert exit_code == 1
        assert any(str(engineering) in line for line in borrow.lines)

    def test_error_of_the_reporter_is_not_taken_for_a_folder_that_cannot_be_used(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        def closed(line: str) -> None:
            """Fail as printing to a closed terminal does."""
            raise BrokenPipeError(line)

        surroundings = Surroundings(git=borrow.git, clock=borrow.clock, report=closed)

        with pytest.raises(BrokenPipeError):
            borrow_skills(borrow.checkout, [archify], surroundings, dry_run=False)

    def test_refused_run_ends_with_how_long_it_took(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        archify.checkout.mkdir(parents=True)

        borrow(archify)

        assert borrow.lines[-1] == "Stopped after 0.0s."

    def test_run_stopped_by_a_failed_clone_ends_with_how_long_it_took(
        self, borrow: Borrowing, home: Path
    ) -> None:
        gone = source(home, "gone", "git@example.com:nobody/gone.git", "skill")

        borrow(gone)

        assert borrow.lines[-1] == "Stopped after 2.0s."


class TestDryRun:
    """Previewing a run."""

    def test_nothing_is_cloned_linked_or_ignored(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        exit_code = borrow(archify, dry_run=True)

        assert exit_code == 0
        assert borrow.git.clones == []
        assert not archify.checkout.exists()
        assert borrow.borrowed() == []
        assert not borrow.ignore_file().exists()

    def test_reports_the_clone_and_the_skills_it_would_link(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        borrow(pocock, dry_run=True)

        assert (
            f"[1/1] matt-pocock: would clone {POCOCK_URL} into {pocock.checkout}"
            in borrow.lines
        )
        assert (
            f"would link: 'skills/engineering/*' from {pocock.checkout} once cloned"
            in borrow.lines
        )

    def test_reports_each_link_of_a_checkout_that_already_exists(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")

        borrow(archify, dry_run=True)

        link = borrow.skill("archify")
        assert f"would link: {link} -> {archify.checkout / 'archify'}" in borrow.lines
        assert not link.is_symlink()

    def test_ignore_file_is_left_as_it_was_when_there_are_links_to_ignore(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")
        borrow.ignore_file().write_text(".venv/\n")

        borrow(archify, dry_run=True)

        assert borrow.ignore_file().read_text() == ".venv/\n"

    def test_ignore_file_is_not_created_when_there_are_links_to_ignore(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")

        borrow(archify, dry_run=True)

        assert not borrow.ignore_file().exists()

    def test_reports_each_path_it_would_ignore(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.already_cloned(archify, "archify")

        borrow(archify, dry_run=True)

        assert (
            f"would ignore: .agents/skills/archify in {borrow.ignore_file()}"
            in borrow.lines
        )

    def test_conflicts_are_still_refused(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        archify.checkout.mkdir(parents=True)

        assert borrow(archify, dry_run=True) == 1


class TestRunningFromTheManifest:
    """Running against a manifest file, as the command line does."""

    def manifest(self, tmp_path: Path, text: str) -> Path:
        """Write ``text`` as a manifest file and return its path."""
        path = tmp_path / "third-party-skills.json"
        path.write_text(text)
        return path

    def borrow_from(
        self, checkout: Path, home: Path, manifest: Path, git: FakeGit
    ) -> int:
        """Run against ``manifest``, keeping what the run says in ``lines``."""
        self.lines: list[str] = []
        result = run(
            checkout,
            home,
            manifest,
            Surroundings(git=git, clock=FakeClock(), report=self.lines.append),
        )
        self.lines.extend(result.lines)
        return result.exit_code

    def test_skills_listed_in_the_manifest_are_borrowed(
        self, checkout: Path, home: Path, git: FakeGit, tmp_path: Path
    ) -> None:
        manifest = self.manifest(
            tmp_path,
            json.dumps(
                [
                    {
                        "name": "archify",
                        "repository": ARCHIFY_URL,
                        "branch": "main",
                        "commit": PINNED,
                        "checkout": "~/foss/archify-skills",
                        "skills": ["archify"],
                    }
                ]
            ),
        )

        exit_code = self.borrow_from(checkout, home, manifest, git)

        link = checkout / ".agents" / "skills" / "archify"
        assert exit_code == 0
        assert link.readlink() == home / "foss" / "archify-skills" / "archify"

    def test_linked_worktree_is_refused(
        self, checkout: Path, home: Path, git: FakeGit, tmp_path: Path
    ) -> None:
        worktree = tmp_path / "worktree"
        worktree.mkdir()
        git_dir = checkout / ".git" / "worktrees" / "feature"
        (worktree / ".git").write_text(f"gitdir: {git_dir}\n")
        manifest = self.manifest(tmp_path, "[]")

        exit_code = self.borrow_from(worktree, home, manifest, git)

        assert exit_code == 1
        assert any(str(checkout) in line for line in self.lines)

    def test_run_refused_from_a_linked_worktree_ends_with_how_long_it_took(
        self, checkout: Path, home: Path, git: FakeGit, tmp_path: Path
    ) -> None:
        worktree = tmp_path / "worktree"
        worktree.mkdir()
        git_dir = checkout / ".git" / "worktrees" / "feature"
        (worktree / ".git").write_text(f"gitdir: {git_dir}\n")

        self.borrow_from(worktree, home, self.manifest(tmp_path, "[]"), git)

        assert self.lines[-1] == "Stopped after 0.0s."

    @pytest.mark.parametrize("text", [None, "not json", "\xff"])
    def test_run_refused_over_its_manifest_ends_with_how_long_it_took(
        self,
        checkout: Path,
        home: Path,
        git: FakeGit,
        tmp_path: Path,
        text: str | None,
    ) -> None:
        manifest = tmp_path / "third-party-skills.json"
        if text is not None:
            manifest.write_bytes(text.encode("latin-1"))

        exit_code = self.borrow_from(checkout, home, manifest, git)

        assert exit_code == 1
        assert self.lines[-1] == "Stopped after 0.0s."

    def test_run_refused_over_a_conflict_says_once_how_long_it_took(
        self, checkout: Path, home: Path, git: FakeGit, tmp_path: Path
    ) -> None:
        (checkout / ".agents" / "skills" / "archify").mkdir()
        entry = {
            "name": "archify",
            "repository": ARCHIFY_URL,
            "branch": "main",
            "commit": PINNED,
            "checkout": "~/foss/archify-skills",
            "skills": ["archify"],
        }
        manifest = self.manifest(tmp_path, json.dumps([entry]))

        exit_code = self.borrow_from(checkout, home, manifest, git)

        assert exit_code == 1
        assert [line for line in self.lines if line.startswith("Stopped after")] == [
            "Stopped after 0.0s."
        ]

    def test_missing_manifest_is_reported(
        self, checkout: Path, home: Path, git: FakeGit, tmp_path: Path
    ) -> None:
        manifest = tmp_path / "nowhere.json"

        exit_code = self.borrow_from(checkout, home, manifest, git)

        assert exit_code == 1
        assert any(str(manifest) in line for line in self.lines)

    def test_invalid_manifest_is_reported_and_borrows_nothing(
        self, checkout: Path, home: Path, git: FakeGit, tmp_path: Path
    ) -> None:
        manifest = self.manifest(tmp_path, '[{"name": "archify"}]')

        exit_code = self.borrow_from(checkout, home, manifest, git)

        assert exit_code == 1
        assert git.clones == []
        assert any(str(manifest) in line for line in self.lines)

    def test_manifest_that_is_not_text_is_reported_and_borrows_nothing(
        self, checkout: Path, home: Path, git: FakeGit, tmp_path: Path
    ) -> None:
        manifest = tmp_path / "third-party-skills.json"
        manifest.write_bytes(b"[\xff\xfe]")

        exit_code = self.borrow_from(checkout, home, manifest, git)

        assert exit_code == 1
        assert git.clones == []
        assert any(
            str(manifest) in line and "not UTF-8 text" in line for line in self.lines
        )


class TestCommandLine:
    """The command-line entry point, with real git and a local repository."""

    @pytest.fixture
    def project(self, checkout: Path, tmp_path: Path) -> Path:
        """A checkout whose manifest pins a local skill source to its first commit."""
        origin = tmp_path / "origin"
        add_skill(origin / "alpha")
        run_git(origin, "init", "--initial-branch", "main")
        run_git(origin, "add", ".")
        run_git(origin, "commit", "--message", "alpha")
        pinned = commit_at(origin)
        (origin / "alpha" / "SKILL.md").write_text("# alpha, later\n")
        run_git(origin, "commit", "--all", "--message", "alpha, later")
        run_git(checkout, "init")
        manifest = checkout / "scripts" / "third-party-skills.json"
        manifest.parent.mkdir()
        manifest.write_text(
            json.dumps(
                [
                    {
                        "name": "demo",
                        "repository": origin.as_uri(),
                        "branch": "main",
                        "commit": pinned,
                        "checkout": "~/foss/demo",
                        "skills": ["alpha"],
                    }
                ]
            )
        )
        return checkout

    def test_home_option_selects_the_home_folder(
        self, project: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["borrow", "--home", str(home)], checkout=project)

        link = project / ".agents" / "skills" / "alpha"
        source_folder = home / "foss" / "demo" / "alpha"
        assert exit_code == 0
        assert link.readlink() == source_folder
        assert (link / "SKILL.md").read_text() == "# alpha\n"
        assert f"linked: {link} -> {source_folder}" in capsys.readouterr().out

    def test_pinned_commit_is_linked_though_the_branch_has_moved_on(
        self, project: Path, home: Path
    ) -> None:
        exit_code = main(["borrow", "--home", str(home)], checkout=project)

        link = project / ".agents" / "skills" / "alpha"
        assert exit_code == 0
        assert (link / "SKILL.md").read_text() == "# alpha\n"

    def test_home_folder_defaults_to_the_persons_own(
        self, project: Path, home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(home))

        exit_code = main(["borrow"], checkout=project)

        assert exit_code == 0
        assert (home / "foss" / "demo" / "alpha" / "SKILL.md").is_file()

    def test_relative_home_is_followed_from_the_working_folder(
        self, project: Path, home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(home.parent)

        exit_code = main(["borrow", "--home", home.name], checkout=project)

        link = project / ".agents" / "skills" / "alpha"
        assert exit_code == 0
        assert link.readlink() == home / "foss" / "demo" / "alpha"
        assert (link / "SKILL.md").read_text() == "# alpha\n"

    def test_dry_run_option_changes_nothing(
        self, project: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["borrow", "--home", str(home), "--dry-run"], checkout=project)

        assert exit_code == 0
        assert list(home.iterdir()) == []
        assert not (project / ".agents" / "skills" / "alpha").is_symlink()
        assert not (project / ".gitignore").exists()
        assert "would clone" in capsys.readouterr().out

    def test_refusal_is_printed_to_the_error_stream(
        self, project: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        in_the_way = project / ".agents" / "skills" / "alpha"
        in_the_way.mkdir()

        exit_code = main(["borrow", "--home", str(home)], checkout=project)

        captured = capsys.readouterr()
        assert exit_code == 1
        assert f"conflict: {in_the_way} is a directory" in captured.err
        assert captured.out == ""

    def test_rule_that_takes_a_link_back_out_under_another_spelling_is_refused(
        self, project: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (project / ".gitignore").write_text(
            "# Locally symlinked third-party skills\n"
            ".agents/skills/alpha\n"
            "\n"
            "!/.agents/skills/alpha\n"
        )

        exit_code = main(["borrow", "--home", str(home)], checkout=project)

        assert exit_code == 1
        assert not (project / ".agents" / "skills" / "alpha").is_symlink()
        assert ".agents/skills/alpha" in capsys.readouterr().err

    def test_checkout_without_git_data_is_borrowed_into(
        self, project: Path, home: Path
    ) -> None:
        shutil.rmtree(project / ".git")

        exit_code = main(["borrow", "--home", str(home)], checkout=project)

        assert exit_code == 0
        assert (project / ".agents" / "skills" / "alpha").is_symlink()

    def test_successful_run_prints_nothing_to_the_error_stream(
        self, project: Path, home: Path, capfd: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["borrow", "--home", str(home), "--dry-run"], checkout=project)

        captured = capfd.readouterr()
        assert exit_code == 0
        assert "Dry run finished" in captured.out
        assert captured.err == ""

    def test_checkout_without_a_manifest_exits_nonzero(
        self, checkout: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["borrow", "--home", str(home)], checkout=checkout)

        assert exit_code == 1
        assert "third-party-skills.json" in capsys.readouterr().err

    def test_link_that_cannot_be_created_exits_nonzero_and_reports_on_stderr(
        self, project: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with locked(project / ".agents" / "skills", 0o555):
            exit_code = main(["borrow", "--home", str(home)], checkout=project)

        captured = capsys.readouterr()
        assert exit_code == 1
        assert "alpha could not be created" in captured.err
        assert "Stopped after" in captured.err
