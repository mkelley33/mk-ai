"""Tests for the one entry point: the commands it offers and how it is run.

What each command does from the command line is tested beside the command:
``link`` in ``test_link_agent_files`` and ``borrow`` in ``test_borrow_skills``.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from mk_ai import main
from shared.checkout import DEFAULT_CHECKOUT

ENTRY_POINT = DEFAULT_CHECKOUT / "scripts" / "mk_ai.py"
USAGE_ERROR = 2


class TestChoosingACommand:
    """Naming the command to run on the command line."""

    def test_no_command_is_refused_and_the_commands_are_named(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as stopped:
            main([], checkout=tmp_path)

        error = capsys.readouterr().err
        assert stopped.value.code == USAGE_ERROR
        assert "link" in error
        assert "borrow" in error

    def test_unknown_command_is_refused(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as stopped:
            main(["install"], checkout=tmp_path)

        assert stopped.value.code == USAGE_ERROR
        assert "install" in capsys.readouterr().err

    def test_option_of_one_command_is_refused_by_the_other(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as stopped:
            main(["borrow", "--unlink", "--home", str(tmp_path)], checkout=tmp_path)

        assert stopped.value.code == USAGE_ERROR
        assert "--unlink" in capsys.readouterr().err
        assert list(tmp_path.iterdir()) == []

    def test_option_placed_before_the_command_is_refused(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as stopped:
            main(["--dry-run", "link", "--home", str(tmp_path)], checkout=tmp_path)

        assert stopped.value.code == USAGE_ERROR
        assert "--dry-run" in capsys.readouterr().err

    def test_help_lists_every_command(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as stopped:
            main(["--help"], checkout=tmp_path)

        listed = capsys.readouterr().out
        assert stopped.value.code == 0
        assert "link" in listed
        assert "borrow" in listed


def test_entry_point_runs_as_a_script_that_finds_its_own_packages() -> None:
    completed = subprocess.run(
        [sys.executable, str(ENTRY_POINT), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "link" in completed.stdout
    assert "borrow" in completed.stdout
