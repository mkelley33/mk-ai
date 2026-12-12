"""Tests for borrowing third-party skills from their skill sources."""

import json
import os
import subprocess
from pathlib import Path, PurePosixPath

import pytest
from borrow_skills import (
    MANIFEST,
    CloneError,
    IgnoreFile,
    IgnoreFileError,
    ManifestError,
    SkillsEntry,
    SkillSource,
    SubprocessGit,
    borrow_skills,
    main,
    parse_manifest,
    run,
)
from checkout import DEFAULT_CHECKOUT

ARCHIFY_URL = "git@example.com:someone/archify.git"
POCOCK_URL = "git@example.com:someone/skills.git"
CLONE_SECONDS = 2.0
IGNORE_HEADER = "# Locally symlinked third-party skills"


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

    def origin_of(self, checkout: Path) -> str | None:
        """Return the repository ``checkout`` was recorded as cloned from."""
        return self.origins.get(checkout)

    def clone(self, repository: str, branch: str, checkout: Path) -> None:
        """Create the skill folders of ``repository``, taking ``CLONE_SECONDS``."""
        self._clock.now += CLONE_SECONDS
        if repository not in self.repositories:
            raise CloneError(f"repository {repository} not found")
        for skill in self.repositories[repository]:
            add_skill(checkout / skill)
        self.origins[checkout] = repository
        self.clones.append((repository, branch, checkout))


def run_git(folder: Path, *arguments: str) -> None:
    """Run real git in ``folder``, untouched by the person's own git settings."""
    environment = os.environ | {
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    subprocess.run(
        ["git", "-C", str(folder), *arguments],
        check=True,
        capture_output=True,
        env=environment,
    )


def add_skill(folder: Path, skill_file: str = "SKILL.md") -> None:
    """Create ``folder`` as a skill folder holding ``skill_file``."""
    folder.mkdir(parents=True)
    (folder / skill_file).write_text(f"# {folder.name}\n")


def source(
    home: Path,
    name: str,
    repository: str,
    *skills: str,
    branch: str = "main",
    exceptions: tuple[str, ...] = (),
) -> SkillSource:
    """Build a skill source whose checkout sits under ``home``."""
    return SkillSource(
        name=name,
        repository=repository,
        branch=branch,
        checkout=home / "foss" / name,
        skills=tuple(SkillsEntry.parse(written) for written in skills),
        exceptions=exceptions,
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
            self.git,
            dry_run=dry_run,
            clock=self.clock,
            report=self._report,
        )
        self.lines.extend(result.lines)
        return result.exit_code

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


class TestParsingTheManifest:
    """Reading the list of skill sources."""

    def entry(self, **changes: object) -> dict[str, object]:
        """Build a valid manifest entry, with ``changes`` applied."""
        return {
            "name": "archify",
            "description": "Diagrams",
            "repository": ARCHIFY_URL,
            "branch": "main",
            "checkout": "~/foss/archify-skills",
            "skills": ["archify"],
        } | changes

    def test_entry_becomes_a_skill_source(self, home: Path) -> None:
        sources = parse_manifest(json.dumps([self.entry()]), home)

        assert sources == (
            SkillSource(
                name="archify",
                repository=ARCHIFY_URL,
                branch="main",
                checkout=home / "foss" / "archify-skills",
                skills=(
                    SkillsEntry(
                        "archify", PurePosixPath("archify"), every_folder_inside=False
                    ),
                ),
            ),
        )

    def test_entry_ending_in_a_star_means_every_skill_folder_inside(
        self, home: Path
    ) -> None:
        entry = self.entry(skills=["skills/engineering/*"])

        sources = parse_manifest(json.dumps([entry]), home)

        assert sources[0].skills == (
            SkillsEntry(
                "skills/engineering/*",
                PurePosixPath("skills/engineering"),
                every_folder_inside=True,
            ),
        )

    def test_lone_star_means_every_skill_folder_at_the_checkout_root(
        self, home: Path
    ) -> None:
        sources = parse_manifest(json.dumps([self.entry(skills=["*"])]), home)

        assert sources[0].skills == (
            SkillsEntry("*", PurePosixPath("."), every_folder_inside=True),
        )

    def test_absolute_checkout_is_kept_as_written(
        self, home: Path, tmp_path: Path
    ) -> None:
        elsewhere = tmp_path / "elsewhere"

        sources = parse_manifest(
            json.dumps([self.entry(checkout=str(elsewhere))]), home
        )

        assert sources[0].checkout == elsewhere

    def test_except_names_the_skill_folders_to_leave_out(self, home: Path) -> None:
        entry = self.entry(**{"except": ["tdd", "why"]})

        sources = parse_manifest(json.dumps([entry]), home)

        assert sources[0].exceptions == ("tdd", "why")

    def test_entry_without_except_leaves_nothing_out(self, home: Path) -> None:
        sources = parse_manifest(json.dumps([self.entry()]), home)

        assert sources[0].exceptions == ()

    def test_description_is_optional(self, home: Path) -> None:
        entry = self.entry()
        del entry["description"]

        assert len(parse_manifest(json.dumps([entry]), home)) == 1

    def test_empty_manifest_has_no_skill_sources(self, home: Path) -> None:
        assert parse_manifest("[]", home) == ()

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("{not json", "not valid JSON"),
            ('{"name": "archify"}', "must be a list"),
            ('["archify"]', "must be an object"),
        ],
    )
    def test_malformed_manifest_is_rejected(
        self, home: Path, text: str, expected: str
    ) -> None:
        with pytest.raises(ManifestError, match=expected):
            parse_manifest(text, home)

    @pytest.mark.parametrize(
        ("changes", "expected"),
        [
            ({"target": ".agents/skills/archify"}, "unknown field 'target'"),
            ({"name": ""}, "'name' must be a non-empty string"),
            ({"repository": 7}, "'repository' must be a non-empty string"),
            ({"branch": None}, "'branch' must be a non-empty string"),
            ({"description": 7}, "'description' must be a string"),
            ({"checkout": "foss/archify"}, "'checkout' must be an absolute path"),
            ({"skills": []}, "'skills' must be a non-empty list"),
            ({"skills": "archify"}, "'skills' must be a non-empty list"),
            ({"skills": [""]}, "is not a path inside the checkout"),
            ({"skills": ["/etc"]}, "is not a path inside the checkout"),
            ({"skills": ["../other"]}, "is not a path inside the checkout"),
            ({"skills": ["skills/*/tdd"]}, "may only end in '/\\*'"),
            ({"skills": ["skills/eng*"]}, "may only end in '/\\*'"),
            ({"except": "tdd"}, "'except' must be a list of skill folder names"),
            ({"except": [7]}, "'except' must be a list of skill folder names"),
            ({"except": [""]}, "'except' must be a list of skill folder names"),
            ({"except": ["a/tdd"]}, "'except' must be a list of skill folder names"),
            ({"except": ["*"]}, "'except' must be a list of skill folder names"),
        ],
    )
    def test_invalid_entry_is_rejected(
        self, home: Path, changes: dict[str, object], expected: str
    ) -> None:
        with pytest.raises(ManifestError, match=expected):
            parse_manifest(json.dumps([self.entry(**changes)]), home)

    def test_missing_field_is_rejected(self, home: Path) -> None:
        entry = self.entry()
        del entry["repository"]

        with pytest.raises(ManifestError, match="'repository' must be a non-empty"):
            parse_manifest(json.dumps([entry]), home)

    def test_error_names_the_entry(self, home: Path) -> None:
        entries = [self.entry(), self.entry(name="second", skills=[])]

        with pytest.raises(ManifestError, match="entry 2"):
            parse_manifest(json.dumps(entries), home)

    def test_two_sources_with_one_name_are_rejected(self, home: Path) -> None:
        entries = [self.entry(), self.entry()]

        with pytest.raises(ManifestError, match="more than one.*'archify'"):
            parse_manifest(json.dumps(entries), home)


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
        borrow.git.origins[pocock.checkout] = POCOCK_URL
        add_skill(engineering / "tdd")
        (engineering / "README.md").write_text("# Engineering\n")
        (engineering / "notes").mkdir()

        borrow(pocock)

        assert borrow.borrowed() == ["tdd"]

    def test_pattern_links_a_disabled_skill_so_it_can_be_enabled_later(
        self, borrow: Borrowing, pocock: SkillSource
    ) -> None:
        engineering = pocock.checkout / "skills" / "engineering"
        borrow.git.origins[pocock.checkout] = POCOCK_URL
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
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL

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
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL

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

        assert "scripts/link_agent_files.py" in borrow.lines[-1]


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
        borrow.ignore_file().write_text("!.agents/skills/archify\n")

        exit_code = borrow(archify)

        assert exit_code == 1
        assert borrow.borrowed() == []
        assert any("!.agents/skills/archify" in line for line in borrow.lines)

    def test_dry_run_reports_an_ignore_file_that_cannot_be_read(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL
        borrow.ignore_file().mkdir()

        assert borrow(archify, dry_run=True) == 1

    def test_existing_ignore_rules_are_kept(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        borrow.ignore_file().write_text(".venv/\n*.log\n")

        borrow(archify)

        assert borrow.ignore_file().read_text().startswith(".venv/\n*.log\n")


class TestIgnoreFile:
    """Adding ignore patterns for borrowed skills to an ignore file."""

    @pytest.fixture
    def ignore_file(self, tmp_path: Path) -> IgnoreFile:
        """An ignore file that does not exist yet."""
        return IgnoreFile(tmp_path / ".gitignore")

    def test_missing_file_is_created_with_a_header_and_the_patterns(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.add([".agents/skills/tdd"])

        text = ignore_file.path.read_text()
        assert text.splitlines()[0].startswith(IGNORE_HEADER)
        assert text.endswith("\n.agents/skills/tdd\n")

    def test_patterns_join_the_existing_block_of_borrowed_skills(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(
            f"{IGNORE_HEADER}\n.agents/skills/archify\n\n.venv/\n"
        )

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_text() == (
            f"{IGNORE_HEADER}\n.agents/skills/archify\n.agents/skills/tdd\n\n.venv/\n"
        )

    def test_file_without_a_block_gets_one_at_the_end(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(".venv/\n")

        ignore_file.add([".agents/skills/tdd"])

        text = ignore_file.path.read_text()
        assert text.startswith(".venv/\n\n")
        assert text.count(IGNORE_HEADER) == 1
        assert text.endswith(".agents/skills/tdd\n")

    def test_file_without_a_final_newline_keeps_its_last_rule_intact(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(".venv/")

        ignore_file.add([".agents/skills/tdd"])

        text = ignore_file.path.read_text()
        assert ".venv/\n" in text
        assert text.endswith(".agents/skills/tdd\n")

    def test_patterns_do_not_join_a_rule_of_the_persons_own_elsewhere(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(
            f"{IGNORE_HEADER}\n.agents/skills/archify\n"
            "\n# mine\n.agents/skills/mk-pr/scratch/\n.venv/\n"
        )

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_text() == (
            f"{IGNORE_HEADER}\n.agents/skills/archify\n.agents/skills/tdd\n"
            "\n# mine\n.agents/skills/mk-pr/scratch/\n.venv/\n"
        )

    def test_rule_under_the_skills_folder_without_the_header_is_not_a_block(
        self, ignore_file: IgnoreFile
    ) -> None:
        before = ".agents/skills/mk-pr/scratch/\n.venv/\n"
        ignore_file.path.write_text(before)

        ignore_file.add([".agents/skills/tdd"])

        text = ignore_file.path.read_text()
        assert text.startswith(f"{before}\n{IGNORE_HEADER}")
        assert text.endswith("\n.agents/skills/tdd\n")

    def test_windows_line_endings_are_kept_and_used_for_what_is_added(
        self, ignore_file: IgnoreFile
    ) -> None:
        before = b"node_modules/\r\n*.log\r\n"
        ignore_file.path.write_bytes(before)

        ignore_file.add([".agents/skills/tdd"])

        after = ignore_file.path.read_bytes()
        assert after.startswith(before)
        assert after.endswith(b"\r\n.agents/skills/tdd\r\n")
        assert after.count(b"\n") == after.count(b"\r\n")

    def test_line_holding_a_form_feed_is_kept_whole(
        self, ignore_file: IgnoreFile
    ) -> None:
        before = b"a\x0cb\n*.log\n"
        ignore_file.path.write_bytes(before)

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_bytes().startswith(before)

    def test_pattern_present_with_windows_line_endings_is_not_added_again(
        self, ignore_file: IgnoreFile
    ) -> None:
        before = b".agents/skills/tdd\r\n"
        ignore_file.path.write_bytes(before)

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_bytes() == before

    def test_pattern_with_a_trailing_slash_does_not_ignore_a_link(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(".agents/skills/tdd/\n")

        missing = ignore_file.missing([".agents/skills/tdd"])

        assert missing == (".agents/skills/tdd",)

    def test_pattern_that_a_later_line_stops_ignoring_is_refused(
        self, ignore_file: IgnoreFile
    ) -> None:
        before = ".agents/skills/tdd\n!.agents/skills/tdd\n"
        ignore_file.path.write_text(before)

        with pytest.raises(IgnoreFileError, match="!.agents/skills/tdd"):
            ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_text() == before

    def test_asking_what_is_missing_refuses_a_pattern_a_line_stops_ignoring(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text("!.agents/skills/tdd\n")

        with pytest.raises(IgnoreFileError, match="!.agents/skills/tdd"):
            ignore_file.missing([".agents/skills/tdd"])

    def test_pattern_ignored_again_after_a_line_stopped_ignoring_it_is_present(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text("!.agents/skills/tdd\n.agents/skills/tdd\n")

        assert ignore_file.missing([".agents/skills/tdd"]) == ()

    def test_folder_where_the_file_belongs_cannot_be_read(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.mkdir()

        with pytest.raises(IgnoreFileError, match="cannot be read"):
            ignore_file.missing([".agents/skills/tdd"])

    def test_file_that_is_not_text_cannot_be_read(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_bytes(b"\xff\xfe not text")

        with pytest.raises(IgnoreFileError, match="UTF-8"):
            ignore_file.missing([".agents/skills/tdd"])

    def test_file_that_cannot_be_written_says_so(self, ignore_file: IgnoreFile) -> None:
        ignore_file.path.write_text(".venv/\n")
        ignore_file.path.chmod(0o444)

        with pytest.raises(IgnoreFileError, match="cannot be written"):
            ignore_file.add([".agents/skills/tdd"])

    def test_pattern_already_present_is_not_added_again(
        self, ignore_file: IgnoreFile
    ) -> None:
        before = f"{IGNORE_HEADER}\n.agents/skills/tdd\n"
        ignore_file.path.write_text(before)

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_text() == before

    def test_no_patterns_leaves_the_file_alone(self, ignore_file: IgnoreFile) -> None:
        ignore_file.path.write_text(".venv/\n")

        ignore_file.add([])

        assert ignore_file.path.read_text() == ".venv/\n"

    def test_no_patterns_does_not_create_the_file(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.add([])

        assert not ignore_file.path.exists()

    def test_missing_lists_only_the_patterns_the_file_lacks(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(".agents/skills/archify\n")

        missing = ignore_file.missing([".agents/skills/archify", ".agents/skills/tdd"])

        assert missing == (".agents/skills/tdd",)

    def test_missing_lists_a_pattern_asked_for_twice_once(
        self, ignore_file: IgnoreFile
    ) -> None:
        missing = ignore_file.missing([".agents/skills/tdd", ".agents/skills/tdd"])

        assert missing == (".agents/skills/tdd",)

    def test_asking_what_is_missing_changes_nothing(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.missing([".agents/skills/tdd"])

        assert not ignore_file.path.exists()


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
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL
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
        archify.checkout.mkdir(parents=True)
        borrow.git.origins[archify.checkout] = ARCHIFY_URL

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
        add_skill(both.checkout / "archify")
        borrow.git.origins[both.checkout] = ARCHIFY_URL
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
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL

        borrow(archify, dry_run=True)

        link = borrow.skill("archify")
        assert f"would link: {link} -> {archify.checkout / 'archify'}" in borrow.lines
        assert not link.is_symlink()

    def test_ignore_file_is_left_as_it_was_when_there_are_links_to_ignore(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL
        borrow.ignore_file().write_text(".venv/\n")

        borrow(archify, dry_run=True)

        assert borrow.ignore_file().read_text() == ".venv/\n"

    def test_ignore_file_is_not_created_when_there_are_links_to_ignore(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL

        borrow(archify, dry_run=True)

        assert not borrow.ignore_file().exists()

    def test_reports_each_path_it_would_ignore(
        self, borrow: Borrowing, archify: SkillSource
    ) -> None:
        add_skill(archify.checkout / "archify")
        borrow.git.origins[archify.checkout] = ARCHIFY_URL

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
            git,
            clock=FakeClock(),
            report=self.lines.append,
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


class TestSubprocessGit:
    """The real git adapter, against a repository on the local disk."""

    @pytest.fixture
    def repository(self, tmp_path: Path) -> str:
        """A repository with a ``main`` and a ``develop`` branch, as a URL."""
        origin = tmp_path / "origin"
        origin.mkdir()

        def commit(text: str) -> None:
            """Commit ``text`` as the content of the one tracked file."""
            (origin / "BRANCH").write_text(text)
            run_git(origin, "add", "BRANCH")
            run_git(origin, "commit", "--message", text.strip())

        run_git(origin, "init", "--initial-branch", "main")
        commit("main\n")
        commit("main again\n")
        run_git(origin, "checkout", "-b", "develop")
        commit("develop\n")
        commit("develop again\n")
        return origin.as_uri()

    def test_clone_checks_out_the_named_branch(
        self, repository: str, tmp_path: Path
    ) -> None:
        checkout = tmp_path / "clones" / "checkout"

        SubprocessGit().clone(repository, "develop", checkout)

        assert (checkout / "BRANCH").read_text() == "develop again\n"

    def test_clone_fetches_only_the_latest_commit(
        self, repository: str, tmp_path: Path
    ) -> None:
        checkout = tmp_path / "checkout"

        SubprocessGit().clone(repository, "main", checkout)

        history = subprocess.run(
            ["git", "-C", str(checkout), "rev-list", "--count", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        assert history.stdout.strip() == "1"

    def test_origin_of_a_clone_is_its_repository(
        self, repository: str, tmp_path: Path
    ) -> None:
        checkout = tmp_path / "checkout"
        git = SubprocessGit()
        git.clone(repository, "main", checkout)

        assert git.origin_of(checkout) == repository

    def test_origin_is_the_url_it_was_cloned_from_despite_a_rewrite_rule(
        self, repository: str, tmp_path: Path
    ) -> None:
        checkout = tmp_path / "checkout"
        git = SubprocessGit()
        git.clone(repository, "main", checkout)
        run_git(checkout, "config", "url.https://mirror.example/.insteadOf", "file://")

        assert git.origin_of(checkout) == repository

    def test_folder_inside_a_checkout_has_no_origin_of_its_own(
        self, repository: str, tmp_path: Path
    ) -> None:
        checkout = tmp_path / "checkout"
        git = SubprocessGit()
        git.clone(repository, "main", checkout)
        inner = checkout / "inner"
        inner.mkdir()

        assert git.origin_of(inner) is None

    def test_path_that_does_not_exist_has_no_origin(self, tmp_path: Path) -> None:
        assert SubprocessGit().origin_of(tmp_path / "nowhere") is None

    def test_clone_of_a_missing_repository_fails(self, tmp_path: Path) -> None:
        missing = (tmp_path / "missing").as_uri()

        with pytest.raises(CloneError, match="exit"):
            SubprocessGit().clone(missing, "main", tmp_path / "checkout")


class TestCommandLine:
    """The command-line entry point, with real git and a local repository."""

    @pytest.fixture
    def project(self, checkout: Path, tmp_path: Path) -> Path:
        """A checkout whose manifest lists one skill source on the local disk."""
        origin = tmp_path / "origin"
        add_skill(origin / "alpha")
        run_git(origin, "init", "--initial-branch", "main")
        run_git(origin, "add", ".")
        run_git(origin, "commit", "--message", "alpha")
        manifest = checkout / "scripts" / "third-party-skills.json"
        manifest.parent.mkdir()
        manifest.write_text(
            json.dumps(
                [
                    {
                        "name": "demo",
                        "repository": origin.as_uri(),
                        "branch": "main",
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
        exit_code = main(["--home", str(home)], checkout=project)

        link = project / ".agents" / "skills" / "alpha"
        source_folder = home / "foss" / "demo" / "alpha"
        assert exit_code == 0
        assert link.readlink() == source_folder
        assert (link / "SKILL.md").read_text() == "# alpha\n"
        assert f"linked: {link} -> {source_folder}" in capsys.readouterr().out

    def test_home_folder_defaults_to_the_persons_own(
        self, project: Path, home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(home))

        exit_code = main([], checkout=project)

        assert exit_code == 0
        assert (home / "foss" / "demo" / "alpha" / "SKILL.md").is_file()

    def test_dry_run_option_changes_nothing(
        self, project: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["--home", str(home), "--dry-run"], checkout=project)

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

        exit_code = main(["--home", str(home)], checkout=project)

        captured = capsys.readouterr()
        assert exit_code == 1
        assert f"conflict: {in_the_way} is a directory" in captured.err
        assert captured.out == ""

    def test_successful_run_prints_nothing_to_the_error_stream(
        self, project: Path, home: Path, capfd: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["--home", str(home), "--dry-run"], checkout=project)

        captured = capfd.readouterr()
        assert exit_code == 0
        assert "Dry run finished" in captured.out
        assert captured.err == ""

    def test_checkout_without_a_manifest_exits_nonzero(
        self, checkout: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["--home", str(home)], checkout=checkout)

        assert exit_code == 1
        assert "third-party-skills.json" in capsys.readouterr().err


def test_manifest_shipped_with_the_repository_can_be_used(home: Path) -> None:
    sources = parse_manifest((DEFAULT_CHECKOUT / MANIFEST).read_text(), home)

    assert sources
    assert all(source.checkout.is_relative_to(home) for source in sources)
