"""Tests for how a command ends: its exit code, its lines, and where they go."""

import pytest

from shared.result import EXIT_OK, EXIT_REFUSED, Result, print_result, refusal

HEADING = "Nothing was done:"


class TestWordingARefusal:
    """Turning the reasons for a refusal into the lines that report it."""

    def test_refusal_is_a_heading_and_one_labelled_line_per_reason(self) -> None:
        lines = refusal(HEADING, "conflict", ["a is a file", "b is a folder"])

        assert lines == (HEADING, "conflict: a is a file", "conflict: b is a folder")

    def test_no_reasons_is_no_refusal(self) -> None:
        assert refusal(HEADING, "conflict", []) == ()

    def test_reason_given_twice_is_listed_once(self) -> None:
        lines = refusal(HEADING, "missing", ["a", "b", "a"])

        assert lines == (HEADING, "missing: a", "missing: b")


class TestPrintingAResult:
    """Sending a result's lines to the stream its exit code calls for."""

    def test_successful_result_goes_to_standard_output(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = print_result(Result(EXIT_OK, ("linked: a", "linked: b")))

        captured = capsys.readouterr()
        assert exit_code == 0
        assert captured.out == "linked: a\nlinked: b\n"
        assert captured.err == ""

    def test_refusal_goes_to_the_error_stream(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = print_result(Result(EXIT_REFUSED, (HEADING, "conflict: a")))

        captured = capsys.readouterr()
        assert exit_code == 1
        assert captured.err == f"{HEADING}\nconflict: a\n"
        assert captured.out == ""

    def test_result_without_lines_prints_nothing(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        exit_code = print_result(Result(EXIT_OK, ()))

        captured = capsys.readouterr()
        assert exit_code == 0
        assert captured.out == ""
        assert captured.err == ""
