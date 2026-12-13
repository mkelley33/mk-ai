"""Tests for adding the patterns of borrowed skills to an ignore file."""

from pathlib import Path

import pytest

from borrowing.ignore_file import IgnoreFile, IgnoreFileError

IGNORE_HEADER = "# Locally symlinked third-party skills"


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

    def test_patterns_stay_above_a_comment_that_follows_the_block_at_once(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(
            f"{IGNORE_HEADER}\n.agents/skills/archify\n# Python\n*.pyc\n"
        )

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_text() == (
            f"{IGNORE_HEADER}\n.agents/skills/archify\n.agents/skills/tdd\n"
            "# Python\n*.pyc\n"
        )

    def test_comment_between_borrowed_skills_is_part_of_the_block(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text(
            f"{IGNORE_HEADER}\n.agents/skills/archify\n# pstack\n"
            ".agents/skills/poteto\n\n.venv/\n"
        )

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_text() == (
            f"{IGNORE_HEADER}\n.agents/skills/archify\n# pstack\n"
            ".agents/skills/poteto\n.agents/skills/tdd\n\n.venv/\n"
        )

    def test_block_without_a_skill_yet_ends_before_a_comment_of_the_persons_own(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.add([".agents/skills/archify"])
        header = ignore_file.path.read_text().removesuffix(".agents/skills/archify\n")
        ignore_file.path.write_text(f"{header}# Python\n*.pyc\n")

        ignore_file.add([".agents/skills/tdd"])

        assert ignore_file.path.read_text() == (
            f"{header}.agents/skills/tdd\n# Python\n*.pyc\n"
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
        ignore_file.path.write_text(
            f"{IGNORE_HEADER}\n.agents/skills/archify\n\n!.agents/skills/tdd\n"
        )

        with pytest.raises(IgnoreFileError, match="!.agents/skills/tdd"):
            ignore_file.missing([".agents/skills/tdd"])

    def test_pattern_added_below_a_line_that_stops_ignoring_it_is_not_refused(
        self, ignore_file: IgnoreFile
    ) -> None:
        ignore_file.path.write_text("!.agents/skills/tdd\n")

        assert ignore_file.missing([".agents/skills/tdd"]) == (".agents/skills/tdd",)
        ignore_file.add([".agents/skills/tdd"])

        text = ignore_file.path.read_text()
        assert text.startswith("!.agents/skills/tdd\n")
        assert text.endswith("\n.agents/skills/tdd\n")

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
