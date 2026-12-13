"""Tests for how a run of borrowing ends, in words."""

from typing import NoReturn

from borrowing.checkout_readying import Surroundings
from borrowing.endings import ending, stopped_result
from shared.result import EXIT_REFUSED

STARTED = 100.0


class GitNeverAsked:
    """A stand-in for git that fails the test that asks it anything."""

    def __getattr__(self, question: str) -> NoReturn:
        """Refuse whatever is asked: wording how a run ends needs no git."""
        raise AssertionError(f"git was asked for {question}")


def surroundings_at(now: float) -> Surroundings:
    """Surroundings whose clock stands at ``now``, and whose git is never asked."""
    return Surroundings(git=GitNeverAsked(), clock=lambda: now, report=print)


class TestEndingOfARunThatWentThrough:
    """The summary that closes a run in which nothing was in the way."""

    def test_skills_and_skill_sources_are_counted(self) -> None:
        lines = ending(3, 2, "4.0s", dry_run=False)

        assert lines[0] == "Borrowed 3 skills from 2 skill sources in 4.0s."

    def test_exactly_one_is_counted_in_the_singular(self) -> None:
        lines = ending(1, 1, "0.5s", dry_run=False)

        assert lines[0] == "Borrowed 1 skill from 1 skill source in 0.5s."

    def test_none_is_counted_in_the_plural(self) -> None:
        lines = ending(0, 0, "0.0s", dry_run=False)

        assert lines[0] == "Borrowed 0 skills from 0 skill sources in 0.0s."

    def test_last_line_names_the_command_for_the_next_step(self) -> None:
        lines = ending(3, 2, "4.0s", dry_run=False)

        assert "`uv run python scripts/mk_ai.py link`" in lines[-1]

    def test_dry_run_ends_with_the_elapsed_time_alone(self) -> None:
        lines = ending(3, 2, "0.1s", dry_run=True)

        assert lines == ("Dry run finished in 0.1s: nothing was changed.",)


class TestEndingOfARunThatWasStopped:
    """The result of a run that something stopped."""

    def test_reasons_are_followed_by_how_long_the_run_took(self) -> None:
        result = stopped_result(("first", "second"), surroundings_at(102.5), STARTED)

        assert result.lines == ("first", "second", "Stopped after 2.5s.")

    def test_stopped_run_is_a_refusal(self) -> None:
        result = stopped_result(("why",), surroundings_at(STARTED), STARTED)

        assert result.exit_code == EXIT_REFUSED
