"""Tests for the layout of a checkout."""

from pathlib import Path

from shared.checkout import skill_names, skills_folder


def test_skills_are_kept_in_one_folder_of_a_checkout(tmp_path: Path) -> None:
    assert skills_folder(tmp_path) == tmp_path / ".agents" / "skills"


def test_skills_are_listed_from_that_folder(tmp_path: Path) -> None:
    skill = skills_folder(tmp_path) / "alpha"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("# alpha\n", encoding="utf-8")

    assert skill_names(tmp_path) == ("alpha",)
