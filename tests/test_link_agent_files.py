"""Tests for linking and unlinking this repository's agent files."""

import os
from pathlib import Path

import pytest

from linking.link_agent_files import run
from mk_ai import main

USER_AGENTS_TEXT = "user agents\n"
COMPANIONS = (
    "CRITICAL_THINKING_PARTNER.md",
    "TYPESCRIPT.md",
    "REACT.md",
    "NEXTJS.md",
    "PYTHON.md",
)
SKILL_NAMES = ("mk-pr", "mk-temp")
OWN_FILE_TEXT = "my own instructions\n"


def add_skill(checkout: Path, name: str) -> None:
    """Add a skill folder with a ``SKILL.md`` to a fake checkout."""
    skill = checkout / ".agents" / "skills" / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(f"# {name}\n")


def companion_text(name: str) -> str:
    """Give the text of one companion file, different for each file."""
    return f"companion {name}\n"


def make_checkout(root: Path) -> Path:
    """Build a fake checkout holding the agent files and two skills."""
    agents = root / ".agents"
    agents.mkdir(parents=True)
    (agents / "USER_AGENTS.md").write_text(USER_AGENTS_TEXT)
    for name in COMPANIONS:
        (agents / name).write_text(companion_text(name))
    for name in SKILL_NAMES:
        add_skill(root, name)
    return root


def link_destinations(home: Path) -> list[Path]:
    """List every destination that linking creates for the fake checkout."""
    return [
        home / ".agents" / "AGENTS.md",
        *(home / ".agents" / name for name in COMPANIONS),
        home / ".agents" / "skills",
        home / ".claude" / "CLAUDE.md",
        *(home / ".claude" / name for name in COMPANIONS),
        *(home / ".claude" / "skills" / name for name in SKILL_NAMES),
    ]


def existing_links(home: Path) -> list[Path]:
    """List the link destinations that exist as symbolic links."""
    return [path for path in link_destinations(home) if path.is_symlink()]


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    """A fake primary checkout: its ``.git`` entry is a directory."""
    root = make_checkout(tmp_path / "checkout")
    (root / ".git").mkdir()
    return root


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """An empty fake home folder."""
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


@pytest.fixture
def worktree(tmp_path: Path, checkout: Path) -> Path:
    """A fake linked worktree of ``checkout``: its ``.git`` entry is a file."""
    root = make_checkout(tmp_path / "worktree")
    git_dir = checkout / ".git" / "worktrees" / "feature"
    (root / ".git").write_text(f"gitdir: {git_dir}\n")
    return root


class TestLinking:
    """Linking a clean home folder."""

    def test_user_agents_file_is_readable_from_the_shared_agent_home(
        self, checkout: Path, home: Path
    ) -> None:
        result = run(checkout, home)

        assert result.exit_code == 0
        assert (home / ".agents" / "AGENTS.md").read_text() == USER_AGENTS_TEXT

    def test_user_agents_file_is_readable_as_claude_instructions(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)

        assert (home / ".claude" / "CLAUDE.md").read_text() == USER_AGENTS_TEXT

    @pytest.mark.parametrize("agent_home", [".agents", ".claude"])
    @pytest.mark.parametrize("companion", COMPANIONS)
    def test_each_companion_file_is_readable_from_each_agent_home(
        self, checkout: Path, home: Path, agent_home: str, companion: str
    ) -> None:
        run(checkout, home)

        linked = home / agent_home / companion
        assert linked.read_text() == companion_text(companion)

    @pytest.mark.parametrize("agent_home", [".agents", ".claude"])
    def test_every_skill_is_readable_from_each_agent_home(
        self, checkout: Path, home: Path, agent_home: str
    ) -> None:
        run(checkout, home)

        skills = home / agent_home / "skills"
        assert sorted(path.name for path in skills.iterdir()) == list(SKILL_NAMES)
        assert (skills / "mk-pr" / "SKILL.md").read_text() == "# mk-pr\n"

    def test_shared_agent_home_links_point_into_the_checkout(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)

        shared = home / ".agents"
        source = checkout / ".agents"
        assert (shared / "AGENTS.md").readlink() == source / "USER_AGENTS.md"
        assert (shared / "skills").readlink() == source / "skills"

    @pytest.mark.parametrize("companion", COMPANIONS)
    def test_shared_companion_link_points_into_the_checkout(
        self, checkout: Path, home: Path, companion: str
    ) -> None:
        run(checkout, home)

        linked = home / ".agents" / companion
        assert linked.readlink() == checkout / ".agents" / companion

    def test_claude_links_go_through_the_shared_agent_home(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)

        claude = home / ".claude"
        assert (claude / "CLAUDE.md").readlink() == Path("../.agents/AGENTS.md")
        assert (claude / "skills" / "mk-pr").readlink() == Path(
            "../../.agents/skills/mk-pr"
        )

    @pytest.mark.parametrize("companion", COMPANIONS)
    def test_claude_companion_link_goes_through_the_shared_agent_home(
        self, checkout: Path, home: Path, companion: str
    ) -> None:
        run(checkout, home)

        linked = home / ".claude" / companion
        assert linked.readlink() == Path("../.agents") / companion

    def test_folder_without_a_skill_file_gets_no_claude_link(
        self, checkout: Path, home: Path
    ) -> None:
        (checkout / ".agents" / "skills" / "notes").mkdir()
        (checkout / ".agents" / "skills" / "README.md").write_text("notes\n")

        run(checkout, home)

        claude_skills = home / ".claude" / "skills"
        assert sorted(path.name for path in claude_skills.iterdir()) == list(
            SKILL_NAMES
        )

    def test_checkout_without_git_data_is_linked(
        self, tmp_path: Path, home: Path
    ) -> None:
        plain_copy = make_checkout(tmp_path / "plain")

        result = run(plain_copy, home)

        assert result.exit_code == 0
        assert (home / ".claude" / "CLAUDE.md").read_text() == USER_AGENTS_TEXT

    def test_each_new_link_is_reported(self, checkout: Path, home: Path) -> None:
        result = run(checkout, home)

        destination = home / ".claude" / "CLAUDE.md"
        assert f"linked: {destination} -> ../.agents/AGENTS.md" in result.lines

    def test_running_again_changes_nothing_and_reports_already_linked(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)

        result = run(checkout, home)

        assert result.exit_code == 0
        assert len(result.lines) == len(link_destinations(home))
        assert all(line.startswith("already linked: ") for line in result.lines)
        assert existing_links(home) == link_destinations(home)

    def test_claude_link_made_by_hand_with_a_full_path_is_already_linked(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        by_hand = home / ".claude" / "skills" / "mk-pr"
        by_hand.unlink()
        by_hand.symlink_to(home / ".agents" / "skills" / "mk-pr")

        result = run(checkout, home)

        assert result.exit_code == 0
        assert f"already linked: {by_hand} -> ../../.agents/skills/mk-pr" in (
            result.lines
        )

    def test_running_again_links_a_skill_added_since(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        add_skill(checkout, "mk-new")

        result = run(checkout, home)

        new_link = home / ".claude" / "skills" / "mk-new"
        assert result.exit_code == 0
        assert (new_link / "SKILL.md").read_text() == "# mk-new\n"

    def test_home_folder_that_cannot_be_written_stops_linking_and_says_why(
        self, checkout: Path, home: Path
    ) -> None:
        claude = home / ".claude"
        claude.mkdir()
        claude.chmod(0o555)

        try:
            result = run(checkout, home)
        finally:
            claude.chmod(0o755)

        assert result.exit_code == 1
        assert any(str(claude / "CLAUDE.md") in line for line in result.lines)
        assert (home / ".agents" / "skills").is_symlink()
        assert any("kept" in line for line in result.lines)


class TestLinkingConflicts:
    """Linking a home folder that already holds something."""

    def test_existing_file_stops_linking_and_is_kept(
        self, checkout: Path, home: Path
    ) -> None:
        own_file = home / ".claude" / "CLAUDE.md"
        own_file.parent.mkdir()
        own_file.write_text(OWN_FILE_TEXT)

        result = run(checkout, home)

        assert result.exit_code == 1
        assert own_file.read_text() == OWN_FILE_TEXT
        assert not own_file.is_symlink()
        assert existing_links(home) == []
        assert f"conflict: {own_file} is a file" in result.lines

    def test_existing_directory_stops_linking_and_is_kept(
        self, checkout: Path, home: Path
    ) -> None:
        own_skill = home / ".agents" / "skills" / "third-party" / "SKILL.md"
        own_skill.parent.mkdir(parents=True)
        own_skill.write_text(OWN_FILE_TEXT)

        result = run(checkout, home)

        assert result.exit_code == 1
        assert own_skill.read_text() == OWN_FILE_TEXT
        assert existing_links(home) == []
        assert f"conflict: {home / '.agents' / 'skills'} is a directory" in (
            result.lines
        )

    @pytest.mark.parametrize("elsewhere_exists", [True, False])
    def test_link_pointing_elsewhere_stops_linking_and_is_kept(
        self, checkout: Path, home: Path, tmp_path: Path, elsewhere_exists: bool
    ) -> None:
        elsewhere = tmp_path / "elsewhere.md"
        if elsewhere_exists:
            elsewhere.write_text(OWN_FILE_TEXT)
        other_link = home / ".agents" / "AGENTS.md"
        other_link.parent.mkdir()
        other_link.symlink_to(elsewhere)

        result = run(checkout, home)

        assert result.exit_code == 1
        assert other_link.readlink() == elsewhere
        assert existing_links(home) == [other_link]
        assert f"conflict: {other_link} is a link to {elsewhere}" in result.lines

    def test_agent_home_that_is_a_file_stops_linking_and_is_kept(
        self, checkout: Path, home: Path
    ) -> None:
        not_a_folder = home / ".agents"
        not_a_folder.write_text(OWN_FILE_TEXT)

        result = run(checkout, home)

        assert result.exit_code == 1
        assert not_a_folder.read_text() == OWN_FILE_TEXT
        assert not (home / ".claude").exists()
        assert f"conflict: {not_a_folder} is not a directory" in result.lines

    def test_every_conflict_is_reported_in_one_run(
        self, checkout: Path, home: Path
    ) -> None:
        (home / ".claude").mkdir()
        (home / ".claude" / "CLAUDE.md").write_text(OWN_FILE_TEXT)
        (home / ".agents" / "skills").mkdir(parents=True)

        result = run(checkout, home)

        conflicts = [line for line in result.lines if line.startswith("conflict: ")]
        assert len(conflicts) == 2

    @pytest.mark.parametrize("companion", COMPANIONS)
    def test_source_missing_from_the_checkout_stops_linking(
        self, checkout: Path, home: Path, companion: str
    ) -> None:
        missing = checkout / ".agents" / companion
        missing.unlink()

        result = run(checkout, home)

        assert result.exit_code == 1
        assert not (home / ".agents").exists()
        assert not (home / ".claude").exists()
        assert f"missing: {missing} is not in this checkout" in result.lines


class TestWorktreeRefusal:
    """Running from a linked worktree."""

    @pytest.mark.parametrize(
        ("unlink", "dry_run"),
        [(False, False), (False, True), (True, False), (True, True)],
    )
    def test_linked_worktree_is_refused_in_every_mode(
        self, worktree: Path, home: Path, unlink: bool, dry_run: bool
    ) -> None:
        result = run(worktree, home, unlink=unlink, dry_run=dry_run)

        assert result.exit_code == 1
        assert list(home.iterdir()) == []

    def test_refusal_names_the_primary_checkout(
        self, worktree: Path, checkout: Path, home: Path
    ) -> None:
        result = run(worktree, home)

        assert any(str(worktree) in line for line in result.lines)
        assert any(line.endswith(f": {checkout}") for line in result.lines)

    def test_worktree_with_a_relative_git_entry_is_refused(
        self, tmp_path: Path, checkout: Path, home: Path
    ) -> None:
        relative_worktree = make_checkout(tmp_path / "relative")
        (relative_worktree / ".git").write_text(
            "gitdir: ../checkout/.git/worktrees/relative\n"
        )

        result = run(relative_worktree, home)

        assert result.exit_code == 1
        assert any(line.endswith(f": {checkout}") for line in result.lines)

    def test_unlinking_from_a_worktree_keeps_existing_links(
        self, worktree: Path, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)

        run(worktree, home, unlink=True)

        assert existing_links(home) == link_destinations(home)


class TestDryRun:
    """Dry runs change nothing."""

    def test_dry_run_of_linking_creates_nothing(
        self, checkout: Path, home: Path
    ) -> None:
        result = run(checkout, home, dry_run=True)

        assert result.exit_code == 0
        assert list(home.iterdir()) == []
        assert len(result.lines) == len(link_destinations(home))
        assert all(line.startswith("would link: ") for line in result.lines)

    def test_dry_run_of_linking_still_reports_conflicts(
        self, checkout: Path, home: Path
    ) -> None:
        own_file = home / ".claude" / "CLAUDE.md"
        own_file.parent.mkdir()
        own_file.write_text(OWN_FILE_TEXT)

        result = run(checkout, home, dry_run=True)

        assert result.exit_code == 1
        assert f"conflict: {own_file} is a file" in result.lines

    def test_dry_run_of_unlinking_removes_nothing(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        stale = home / ".claude" / "skills" / "caveman"
        stale.symlink_to("../../.agents/skills/caveman")

        result = run(checkout, home, unlink=True, dry_run=True)

        assert result.exit_code == 0
        assert existing_links(home) == link_destinations(home)
        assert stale.is_symlink()
        assert all(line.startswith("would unlink") for line in result.lines)
        assert any(str(stale) in line for line in result.lines)


class TestUnlinking:
    """Removing what linking put in place."""

    def test_unlinking_removes_every_link(self, checkout: Path, home: Path) -> None:
        run(checkout, home)

        result = run(checkout, home, unlink=True)

        assert result.exit_code == 0
        assert existing_links(home) == []
        assert f"unlinked: {home / '.claude' / 'CLAUDE.md'}" in result.lines

    def test_unlinking_keeps_the_checkout_files(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)

        run(checkout, home, unlink=True)

        source = checkout / ".agents"
        assert (source / "USER_AGENTS.md").read_text() == USER_AGENTS_TEXT
        for name in COMPANIONS:
            assert (source / name).read_text() == companion_text(name)
        assert (source / "skills" / "mk-pr" / "SKILL.md").read_text() == "# mk-pr\n"

    def test_unlinking_a_home_that_was_never_linked_reports_not_linked(
        self, checkout: Path, home: Path
    ) -> None:
        result = run(checkout, home, unlink=True)

        assert result.exit_code == 0
        assert list(home.iterdir()) == []
        assert all(line.startswith("not linked: ") for line in result.lines)

    def test_unlinking_leaves_a_real_file_alone(
        self, checkout: Path, home: Path
    ) -> None:
        own_file = home / ".claude" / "CLAUDE.md"
        own_file.parent.mkdir()
        own_file.write_text(OWN_FILE_TEXT)

        result = run(checkout, home, unlink=True)

        assert result.exit_code == 0
        assert own_file.read_text() == OWN_FILE_TEXT
        assert f"left alone: {own_file} is a file" in result.lines

    def test_unlinking_leaves_a_real_skills_directory_alone(
        self, checkout: Path, home: Path
    ) -> None:
        own_skill = home / ".agents" / "skills" / "third-party" / "SKILL.md"
        own_skill.parent.mkdir(parents=True)
        own_skill.write_text(OWN_FILE_TEXT)

        run(checkout, home, unlink=True)

        assert own_skill.read_text() == OWN_FILE_TEXT

    def test_unlinking_leaves_a_link_pointing_elsewhere_alone(
        self, checkout: Path, home: Path, tmp_path: Path
    ) -> None:
        elsewhere = tmp_path / "moved-checkout" / "USER_AGENTS.md"
        other_link = home / ".agents" / "AGENTS.md"
        other_link.parent.mkdir()
        other_link.symlink_to(elsewhere)

        result = run(checkout, home, unlink=True)

        assert other_link.readlink() == elsewhere
        assert f"left alone: {other_link} is a link to {elsewhere}" in result.lines

    def test_unlinking_does_not_judge_a_link_from_the_working_folder(
        self,
        checkout: Path,
        home: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        working_folder = tmp_path / "work" / "a" / "b"
        working_folder.mkdir(parents=True)
        unrelated = tmp_path / "work" / ".agents" / "skills" / "mk-pr"
        unrelated.mkdir(parents=True)
        other_link = home / ".claude" / "skills" / "mk-pr"
        other_link.parent.mkdir(parents=True)
        other_link.symlink_to(unrelated)
        monkeypatch.chdir(working_folder)

        result = run(checkout, home, unlink=True)

        assert other_link.readlink() == unrelated
        assert f"left alone: {other_link} is a link to {unrelated}" in result.lines

    def test_unlinking_leaves_a_link_made_by_hand_to_the_same_place_alone(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        by_hand = home / ".claude" / "skills" / "mk-pr"
        by_hand.unlink()
        full_path = home / ".agents" / "skills" / "mk-pr"
        by_hand.symlink_to(full_path)

        result = run(checkout, home, unlink=True)

        assert by_hand.readlink() == full_path
        assert any(
            line.startswith(f"left alone: {by_hand} is a link to {full_path}")
            for line in result.lines
        )

    def test_dry_run_of_unlinking_does_not_offer_to_remove_a_link_made_by_hand(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        by_hand = home / ".agents" / "skills"
        by_hand.unlink()
        by_hand.symlink_to(Path("..") / ".." / "checkout" / ".agents" / "skills")
        assert by_hand.resolve() == (checkout / ".agents" / "skills").resolve()

        result = run(checkout, home, unlink=True, dry_run=True)

        assert f"would unlink: {by_hand}" not in result.lines
        assert any(line.startswith(f"left alone: {by_hand}") for line in result.lines)

    def test_unlinking_leaves_a_link_spelled_with_a_trailing_slash_alone(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        by_hand = home / ".agents" / "skills"
        by_hand.unlink()
        spelled = f"{checkout / '.agents' / 'skills'}/"
        os.symlink(spelled, by_hand)

        result = run(checkout, home, unlink=True)

        assert os.readlink(by_hand) == spelled
        assert any(line.startswith(f"left alone: {by_hand}") for line in result.lines)

    def test_unlinking_leaves_a_link_spelled_with_spare_steps_alone(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        by_hand = home / ".claude" / "CLAUDE.md"
        by_hand.unlink()
        spelled = ".././.agents//AGENTS.md"
        os.symlink(spelled, by_hand)

        result = run(checkout, home, unlink=True, dry_run=True)

        assert f"would unlink: {by_hand}" not in result.lines
        assert any(line.startswith(f"left alone: {by_hand}") for line in result.lines)


class TestUnlinkingStaleSkillLinks:
    """Clearing dangling Claude skill links of the form linking writes."""

    def test_dangling_link_of_the_same_form_is_removed(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        stale = home / ".claude" / "skills" / "caveman"
        stale.symlink_to("../../.agents/skills/caveman")

        result = run(checkout, home, unlink=True)

        assert not stale.is_symlink()
        assert (
            f"unlinked stale link: {stale} -> ../../.agents/skills/caveman"
            in result.lines
        )

    def test_dangling_link_is_removed_when_nothing_else_is_linked(
        self, checkout: Path, home: Path
    ) -> None:
        stale = home / ".claude" / "skills" / "caveman"
        stale.parent.mkdir(parents=True)
        stale.symlink_to("../../.agents/skills/caveman")

        run(checkout, home, unlink=True)

        assert not stale.is_symlink()

    def test_link_left_behind_by_a_skill_removed_from_the_checkout_is_removed(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        removed_skill = checkout / ".agents" / "skills" / "mk-temp"
        (removed_skill / "SKILL.md").unlink()
        removed_skill.rmdir()

        run(checkout, home, unlink=True)

        assert not (home / ".claude" / "skills" / "mk-temp").is_symlink()

    @pytest.mark.parametrize(
        "stored_target",
        [
            "/Volumes/unplugged/skills/foo",
            "../.agents/skills/foo",
            "../../.agents/skills/nested/foo",
            "../../.agents/other/foo",
        ],
    )
    def test_dangling_link_of_another_form_is_kept(
        self, checkout: Path, home: Path, stored_target: str
    ) -> None:
        run(checkout, home)
        other = home / ".claude" / "skills" / "foo"
        other.symlink_to(stored_target)

        run(checkout, home, unlink=True)

        assert other.readlink() == Path(stored_target)

    def test_same_form_link_to_an_installed_skill_is_kept(
        self, checkout: Path, home: Path
    ) -> None:
        installed = home / ".agents" / "skills" / "third-party"
        installed.mkdir(parents=True)
        live = home / ".claude" / "skills" / "third-party"
        live.parent.mkdir(parents=True)
        live.symlink_to("../../.agents/skills/third-party")

        run(checkout, home, unlink=True)

        assert live.is_symlink()
        assert installed.is_dir()

    def test_link_that_only_dangles_once_unlinking_starts_is_kept(
        self, checkout: Path, home: Path
    ) -> None:
        (checkout / ".agents" / "skills" / "notes").mkdir()
        run(checkout, home)
        live = home / ".claude" / "skills" / "notes"
        live.symlink_to("../../.agents/skills/notes")

        run(checkout, home, unlink=True)

        assert live.is_symlink()

    def test_dangling_link_outside_the_claude_skills_folder_is_kept(
        self, checkout: Path, home: Path
    ) -> None:
        run(checkout, home)
        outside = home / ".claude" / "elsewhere" / "caveman"
        outside.parent.mkdir()
        outside.symlink_to("../../.agents/skills/caveman")

        run(checkout, home, unlink=True)

        assert outside.is_symlink()

    def test_plain_linking_never_removes_a_dangling_link(
        self, checkout: Path, home: Path
    ) -> None:
        stale = home / ".claude" / "skills" / "caveman"
        stale.parent.mkdir(parents=True)
        stale.symlink_to("../../.agents/skills/caveman")

        result = run(checkout, home)

        assert result.exit_code == 0
        assert stale.is_symlink()


class TestCommandLine:
    """The command-line entry point."""

    def test_home_option_selects_the_home_folder(
        self, checkout: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["link", "--home", str(home)], checkout=checkout)

        assert exit_code == 0
        assert (home / ".claude" / "CLAUDE.md").read_text() == USER_AGENTS_TEXT
        assert f"linked: {home / '.claude' / 'CLAUDE.md'}" in capsys.readouterr().out

    def test_home_folder_defaults_to_the_persons_own(
        self, checkout: Path, home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(home))

        exit_code = main(["link"], checkout=checkout)

        assert exit_code == 0
        assert (home / ".claude" / "CLAUDE.md").read_text() == USER_AGENTS_TEXT

    def test_home_option_may_start_at_the_persons_own_home_folder(
        self, checkout: Path, home: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(home))
        # Were the tilde taken for the name of a folder, it would be made here.
        monkeypatch.chdir(home)

        exit_code = main(["link", "--home", "~/sandbox"], checkout=checkout)

        linked = home / "sandbox" / ".claude" / "CLAUDE.md"
        assert exit_code == 0
        assert linked.read_text() == USER_AGENTS_TEXT

    def test_dry_run_option_creates_nothing(
        self, checkout: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = main(["link", "--home", str(home), "--dry-run"], checkout=checkout)

        assert exit_code == 0
        assert list(home.iterdir()) == []
        assert "would link: " in capsys.readouterr().out

    def test_unlink_option_removes_the_links(self, checkout: Path, home: Path) -> None:
        main(["link", "--home", str(home)], checkout=checkout)

        exit_code = main(["link", "--home", str(home), "--unlink"], checkout=checkout)

        assert exit_code == 0
        assert existing_links(home) == []

    def test_conflict_exits_nonzero_and_reports_on_stderr(
        self, checkout: Path, home: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        own_file = home / ".claude" / "CLAUDE.md"
        own_file.parent.mkdir()
        own_file.write_text(OWN_FILE_TEXT)

        exit_code = main(["link", "--home", str(home)], checkout=checkout)

        captured = capsys.readouterr()
        assert exit_code == 1
        assert f"conflict: {own_file} is a file" in captured.err
        assert captured.out == ""
