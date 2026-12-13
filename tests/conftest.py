"""Fixtures every test gets."""

import os
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def _empty_config_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder for per-person settings that holds none."""
    return tmp_path_factory.mktemp("config-home")


@pytest.fixture(autouse=True)
def _no_personal_git_settings(
    monkeypatch: pytest.MonkeyPatch, _empty_config_home: Path
) -> None:
    """Keep the git settings of whoever runs the tests out of every test.

    A test that runs real git would otherwise pass or fail by what that
    person's own git configuration happens to say. That is their settings
    files, and also the ignore file git reads from their settings folder
    when no setting names another.
    """
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(_empty_config_home))
