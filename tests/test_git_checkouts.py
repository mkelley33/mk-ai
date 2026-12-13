"""Tests for the adapter that runs the real git."""

import os
import subprocess
from pathlib import Path

import pytest
from git_checkouts import CloneError, GitError, SubprocessGit
from local_git import run_git


def test_real_git_runs_without_the_persons_own_settings() -> None:
    listed = subprocess.run(
        ["git", "config", "--global", "--list"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert listed.stdout == ""


def test_real_git_reads_no_ignore_file_of_the_persons_own() -> None:
    config_home = Path(os.environ["XDG_CONFIG_HOME"])

    assert not (config_home / "git").exists()


class TestSubprocessGit:
    """The real git adapter, against a repository on the local disk."""

    def test_origin_cannot_be_asked_for_when_git_cannot_be_run(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / ".git").mkdir()
        monkeypatch.setenv("PATH", "")

        with pytest.raises(GitError, match="could not be run"):
            SubprocessGit().origin_of(tmp_path)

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

    def test_origin_is_found_when_the_persons_git_names_remotes_otherwise(
        self, repository: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        settings = tmp_path / "gitconfig"
        settings.write_text("[clone]\n\tdefaultRemoteName = upstream\n")
        monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(settings))
        checkout = tmp_path / "checkout"

        SubprocessGit().clone(repository, "main", checkout)

        assert SubprocessGit().origin_of(checkout) == repository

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


class TestAskingWhatGitIgnores:
    """Asking the real git which paths of a checkout it would not ignore."""

    @pytest.fixture
    def checkout(self, tmp_path: Path) -> Path:
        """An empty repository to write ignore rules into."""
        folder = tmp_path / "checkout"
        folder.mkdir()
        run_git(folder, "init")
        return folder

    def unignored(self, checkout: Path, rules: str, *paths: str) -> tuple[str, ...]:
        """Ask about ``paths`` with ``rules`` as the checkout's ignore file."""
        (checkout / ".gitignore").write_text(rules)
        return SubprocessGit().unignored(checkout, paths)

    def test_path_with_a_pattern_is_ignored(self, checkout: Path) -> None:
        rules = ".agents/skills/alpha\n"

        assert self.unignored(checkout, rules, ".agents/skills/alpha") == ()

    def test_path_without_a_pattern_is_not_ignored(self, checkout: Path) -> None:
        rules = ".agents/skills/alpha\n"

        assert self.unignored(
            checkout, rules, ".agents/skills/alpha", ".agents/skills/beta"
        ) == (".agents/skills/beta",)

    @pytest.mark.parametrize(
        "negation",
        ["!.agents/skills/alpha", "!/.agents/skills/alpha", "!.agents/skills/a*"],
    )
    def test_path_a_later_rule_takes_back_out_is_not_ignored(
        self, checkout: Path, negation: str
    ) -> None:
        rules = f".agents/skills/alpha\n{negation}\n"

        assert self.unignored(checkout, rules, ".agents/skills/alpha") == (
            ".agents/skills/alpha",
        )

    def test_link_is_not_ignored_by_a_pattern_for_a_folder(
        self, checkout: Path, tmp_path: Path
    ) -> None:
        (checkout / ".agents" / "skills").mkdir(parents=True)
        (checkout / ".agents" / "skills" / "alpha").symlink_to(tmp_path)
        rules = ".agents/skills/alpha/\n"

        assert self.unignored(checkout, rules, ".agents/skills/alpha") == (
            ".agents/skills/alpha",
        )

    def test_link_that_already_exists_is_ignored_by_its_pattern(
        self, checkout: Path, tmp_path: Path
    ) -> None:
        (checkout / ".agents" / "skills").mkdir(parents=True)
        (checkout / ".agents" / "skills" / "alpha").symlink_to(tmp_path)
        rules = ".agents/skills/alpha\n"

        assert self.unignored(checkout, rules, ".agents/skills/alpha") == ()

    def test_link_that_git_already_tracks_is_not_ignored(
        self, checkout: Path, tmp_path: Path
    ) -> None:
        (checkout / ".agents" / "skills").mkdir(parents=True)
        (checkout / ".agents" / "skills" / "alpha").symlink_to(tmp_path)
        run_git(checkout, "add", ".agents/skills/alpha")
        run_git(checkout, "commit", "--message", "track a link")
        rules = ".agents/skills/alpha\n"

        assert self.unignored(checkout, rules, ".agents/skills/alpha") == (
            ".agents/skills/alpha",
        )

    def test_path_with_a_space_or_an_accent_is_asked_about_as_written(
        self, checkout: Path
    ) -> None:
        rules = ".agents/skills/my skill\n.agents/skills/café\n"

        assert (
            self.unignored(
                checkout, rules, ".agents/skills/my skill", ".agents/skills/café"
            )
            == ()
        )

    def test_no_paths_is_nothing_to_ask(self, tmp_path: Path) -> None:
        assert SubprocessGit().unignored(tmp_path / "nowhere", ()) == ()

    def test_folder_without_git_data_has_nothing_git_could_track(
        self, tmp_path: Path
    ) -> None:
        assert SubprocessGit().unignored(tmp_path, [".agents/skills/alpha"]) == ()

    def test_folder_whose_git_data_is_no_repository_cannot_be_asked(
        self, tmp_path: Path
    ) -> None:
        (tmp_path / ".git").mkdir()

        with pytest.raises(GitError, match="exit"):
            SubprocessGit().unignored(tmp_path, [".agents/skills/alpha"])

    def test_git_that_cannot_be_run_cannot_be_asked(
        self, checkout: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PATH", "")

        with pytest.raises(GitError, match="could not be run"):
            SubprocessGit().unignored(checkout, [".agents/skills/alpha"])
