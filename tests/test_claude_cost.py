"""Tests for the usage cost script of the mk-usage skill, run as the skill runs it.

Every test hands the script a projects folder of its own, so none reads the
usage logs of whoever runs the tests.
"""

import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from shared.checkout import DEFAULT_CHECKOUT

SCRIPT = (
    DEFAULT_CHECKOUT / ".agents" / "skills" / "mk-usage" / "scripts" / "claude_cost.py"
)
# The month and last-30-days windows only have a start, which is never later
# than today, so these two timestamps fall the same way whenever the tests run.
INSIDE_EVERY_WINDOW = "2999-01-15T10:00:00Z"
BEFORE_EVERY_WINDOW = "2001-01-01T00:00:00Z"
MILLION = 1_000_000

# Every line of the report that carries a figure: all of it but the heading
# above and the closing note below, each of which is set off by a blank line.
REPORT_FIGURES = """\
  ----------------------------------------------------
  tokens                       count
  input                    2,500,107
  output                   3,250,200
  cache write                400,000
  cache read               3,000,300
  ----------------------------------------------------

  By model (API list price)
    claude-opus-4-5                     $59.00
    claude-sonnet-4-5                   $18.00
    claude-haiku-3-5                     $1.40
    claude-haiku-4-5                     $0.00
    mystery-model-1                      $0.00
  ----------------------------------------------------
  API list-price cost                 $78.40
  Max subscription                   $100.00
  ----------------------------------------------------
  Subscription underused: API would cost only $78.40 (78% of $100 break-even).
  note: unpriced model(s): mystery-model-1
"""

EMPTY_JSON_REPORT = """{
  "window": "all",
  "plan_cost": 100.0,
  "api_cost": 0,
  "tokens": {
    "input": 0,
    "output": 0,
    "cache_write": 0,
    "cache_read": 0
  },
  "by_model": {},
  "unpriced_models": []
}
"""


def usage(
    input_tokens: int | None = 0,
    output_tokens: int | None = 0,
    cache_write: int | None = 0,
    cache_read: int | None = 0,
) -> dict[str, int | None]:
    """Build the token counts of one response, as a log records them."""
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cache_creation_input_tokens": cache_write,
        "cache_read_input_tokens": cache_read,
    }


def logged(
    model: str,
    tokens: dict[str, int | None],
    *,
    at: str | None = INSIDE_EVERY_WINDOW,
    message_id: str | None = None,
    **entry_ids: str,
) -> str:
    """Build one line of a log: a response from ``model`` that used ``tokens``."""
    message: dict[str, object] = {"model": model, "usage": tokens}
    if message_id is not None:
        message["id"] = message_id
    entry: dict[str, object] = {"message": message, **entry_ids}
    if at is not None:
        entry["timestamp"] = at
    return json.dumps(entry)


def run_script(
    projects: Path, *flags: str, interpreter_options: Sequence[str] = ()
) -> str:
    """Run the script on the logs under ``projects`` and return what it printed.

    Args:
        projects: The projects folder whose logs the script reads.
        flags: The options handed to the script.
        interpreter_options: The options handed to Python itself.
    """
    command = [sys.executable, *interpreter_options, str(SCRIPT)]
    completed = subprocess.run(
        [*command, "--projects-dir", str(projects), *flags],
        capture_output=True,
        encoding="utf-8",
        env=os.environ | {"PYTHONUTF8": "1"},
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    return completed.stdout


def report(projects: Path, *flags: str) -> dict:
    """Run the script for its JSON report, over all time unless ``flags`` say."""
    return json.loads(run_script(projects, "--window", "all", "--json", *flags))


@pytest.fixture
def projects(tmp_path: Path) -> Path:
    """An empty projects folder for a test to put logs in."""
    folder = tmp_path / "projects"
    folder.mkdir()
    return folder


def write_log(projects: Path, name: str, *lines: str) -> None:
    """Write ``lines`` as the log ``name``, a path inside the projects folder."""
    log = projects / name
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def write_mixed_logs(projects: Path) -> None:
    """Write two logs holding five models, a duplicate, and lines to skip."""
    write_log(
        projects,
        "project-a/session.jsonl",
        logged(
            "claude-opus-4-5",
            usage(MILLION, 2 * MILLION, 400_000, 3 * MILLION),
            message_id="msg_1",
        ),
        logged("claude-opus-4-5", usage(MILLION, 2 * MILLION), message_id="msg_1"),
        "",
        "not json at all",
        json.dumps({"timestamp": INSIDE_EVERY_WINDOW, "message": {"role": "user"}}),
        logged("claude-sonnet-4-5", usage(MILLION, MILLION), at=BEFORE_EVERY_WINDOW),
        logged("<synthetic>", usage(5, 5)),
        logged("mystery-model-1", usage(7, None), requestId="req_9"),
    )
    write_log(
        projects,
        "project-a/nested/deeper.jsonl",
        logged("claude-haiku-3-5", usage(500_000, 250_000), uuid="u1"),
        logged("claude-haiku-4-5", usage(100, 200, cache_read=300), at=None),
    )
    (projects / "project-b").mkdir()
    (projects / "project-b" / "notes.txt").write_text("not a log\n")


class TestReadingTheLogs:
    """Which lines of which files count as a response that used tokens."""

    def test_tokens_of_a_response_are_counted_by_kind(self, projects: Path) -> None:
        write_log(projects, "a.jsonl", logged("claude-opus-4-5", usage(1, 2, 3, 4)))

        assert report(projects)["tokens"] == {
            "input": 1,
            "output": 2,
            "cache_write": 3,
            "cache_read": 4,
        }

    def test_logs_are_read_from_every_folder_below_the_projects_folder(
        self, projects: Path
    ) -> None:
        write_log(projects, "a/one.jsonl", logged("claude-opus-4-5", usage(1)))
        write_log(projects, "a/b/c/two.jsonl", logged("claude-opus-4-5", usage(10)))

        assert report(projects)["tokens"]["input"] == 11

    def test_file_that_is_not_a_log_is_not_read(self, projects: Path) -> None:
        write_log(projects, "a/notes.txt", logged("claude-opus-4-5", usage(1)))

        assert report(projects)["by_model"] == {}

    @pytest.mark.parametrize(
        "shared_id",
        [{"message_id": "msg_1"}, {"requestId": "req_1"}, {"uuid": "uuid_1"}],
    )
    def test_response_logged_twice_is_counted_once(
        self, projects: Path, shared_id: dict[str, str]
    ) -> None:
        line = logged("claude-opus-4-5", usage(5), **shared_id)
        write_log(projects, "a.jsonl", line, line)

        assert report(projects)["tokens"]["input"] == 5

    def test_responses_without_any_id_are_each_counted(self, projects: Path) -> None:
        line = logged("claude-opus-4-5", usage(5))
        write_log(projects, "a.jsonl", line, line)

        assert report(projects)["tokens"]["input"] == 10

    def test_lines_that_record_no_usage_are_skipped(self, projects: Path) -> None:
        write_log(
            projects,
            "a.jsonl",
            "",
            "not json at all",
            json.dumps({"message": {"role": "user"}}),
            json.dumps({"type": "summary"}),
            logged("claude-opus-4-5", usage(5)),
        )

        assert report(projects)["tokens"]["input"] == 5

    @pytest.mark.parametrize("model", ["<synthetic>", ""])
    def test_response_from_no_real_model_is_skipped(
        self, projects: Path, model: str
    ) -> None:
        write_log(projects, "a.jsonl", logged(model, usage(5)))

        assert report(projects)["by_model"] == {}

    def test_token_count_recorded_as_null_counts_as_none(self, projects: Path) -> None:
        tokens = usage(7, None, None, None)
        write_log(projects, "a.jsonl", logged("claude-opus-4-5", tokens))

        assert report(projects)["tokens"] == {
            "input": 7,
            "output": 0,
            "cache_write": 0,
            "cache_read": 0,
        }


class TestWindows:
    """Which responses a time window takes in."""

    @pytest.fixture
    def three_ages(self, projects: Path) -> Path:
        """Logs with one old response, one new, and one with no timestamp."""
        write_log(
            projects,
            "a.jsonl",
            logged("claude-opus-4-5", usage(1), at=BEFORE_EVERY_WINDOW),
            logged("claude-opus-4-5", usage(10), at=INSIDE_EVERY_WINDOW),
            logged("claude-opus-4-5", usage(100), at=None),
        )
        return projects

    def test_all_time_takes_in_every_response(self, three_ages: Path) -> None:
        assert report(three_ages, "--window", "all")["tokens"]["input"] == 111

    @pytest.mark.parametrize("window", ["month", "last30"])
    def test_window_with_a_start_leaves_out_what_is_older_or_undated(
        self, three_ages: Path, window: str
    ) -> None:
        assert report(three_ages, "--window", window)["tokens"]["input"] == 10

    def test_window_defaults_to_the_current_month(self, three_ages: Path) -> None:
        reported = json.loads(run_script(three_ages, "--json"))

        assert reported["window"] == "month"
        assert reported["tokens"]["input"] == 10

    def test_timestamp_that_cannot_be_read_counts_as_undated(
        self, projects: Path
    ) -> None:
        write_log(projects, "a.jsonl", logged("claude-opus-4-5", usage(5), at="soon"))

        assert report(projects, "--window", "all")["tokens"]["input"] == 5
        assert report(projects, "--window", "month")["tokens"]["input"] == 0


class TestPricing:
    """What the tokens of a model cost at list prices."""

    @pytest.mark.parametrize(
        ("model", "cost_of_a_million_input_tokens"),
        [
            ("claude-fable-5-2", 10.0),
            ("claude-mythos-5-2", 10.0),
            ("claude-opus-4-1", 15.0),
            ("claude-opus-4-5", 5.0),
            ("claude-sonnet-4-5", 3.0),
            ("claude-haiku-3-5", 0.8),
            ("claude-haiku-4-5", 1.0),
            ("Claude-OPUS-4-5", 5.0),
        ],
    )
    def test_model_is_priced_by_the_first_name_its_id_holds(
        self, projects: Path, model: str, cost_of_a_million_input_tokens: float
    ) -> None:
        write_log(projects, "a.jsonl", logged(model, usage(MILLION)))

        reported = report(projects)

        assert reported["by_model"][model]["cost"] == cost_of_a_million_input_tokens
        assert reported["unpriced_models"] == []

    def test_each_kind_of_token_has_its_own_rate(self, projects: Path) -> None:
        every_kind = usage(MILLION, MILLION, MILLION, MILLION)
        write_log(projects, "a.jsonl", logged("claude-opus-4-5", every_kind))

        assert report(projects)["api_cost"] == 5.0 + 25.0 + 6.25 + 0.5

    def test_model_without_a_price_costs_nothing_and_is_named(
        self, projects: Path
    ) -> None:
        write_log(projects, "a.jsonl", logged("mystery-model-1", usage(MILLION)))

        reported = report(projects)

        assert reported["api_cost"] == 0.0
        assert reported["tokens"]["input"] == MILLION
        assert reported["unpriced_models"] == ["mystery-model-1"]

    def test_cost_is_the_total_of_every_model_rounded_to_cents(
        self, projects: Path
    ) -> None:
        write_log(
            projects,
            "a.jsonl",
            logged("claude-opus-4-5", usage(MILLION)),
            logged("claude-sonnet-4-5", usage(1_234)),
        )

        assert report(projects)["api_cost"] == 5.0


class TestJsonReport:
    """The report for another tool to read."""

    def test_report_holds_the_totals_and_each_model(self, projects: Path) -> None:
        write_mixed_logs(projects)

        reported = report(projects, "--plan-cost", "200")

        assert reported == {
            "window": "all",
            "plan_cost": 200.0,
            "api_cost": 78.4,
            "tokens": {
                "input": 2_500_107,
                "output": 3_250_200,
                "cache_write": 400_000,
                "cache_read": 3_000_300,
            },
            "by_model": {
                "claude-opus-4-5": {
                    "cost": 59.0,
                    "input": MILLION,
                    "output": 2 * MILLION,
                    "cache_write": 400_000,
                    "cache_read": 3 * MILLION,
                },
                "claude-sonnet-4-5": {
                    "cost": 18.0,
                    "input": MILLION,
                    "output": MILLION,
                    "cache_write": 0,
                    "cache_read": 0,
                },
                "mystery-model-1": {
                    "cost": 0.0,
                    "input": 7,
                    "output": 0,
                    "cache_write": 0,
                    "cache_read": 0,
                },
                "claude-haiku-3-5": {
                    "cost": 1.4,
                    "input": 500_000,
                    "output": 250_000,
                    "cache_write": 0,
                    "cache_read": 0,
                },
                "claude-haiku-4-5": {
                    "cost": 0.0,
                    "input": 100,
                    "output": 200,
                    "cache_write": 0,
                    "cache_read": 300,
                },
            },
            "unpriced_models": ["mystery-model-1"],
        }

    def test_report_of_no_usage_is_printed_exactly(self, projects: Path) -> None:
        printed = run_script(projects, "--window", "all", "--json")

        assert printed == EMPTY_JSON_REPORT

    def test_projects_folder_that_does_not_exist_holds_no_usage(
        self, projects: Path
    ) -> None:
        printed = run_script(projects / "missing", "--window", "all", "--json")

        assert printed == EMPTY_JSON_REPORT


class TestTextReport:
    """The report for a person to read."""

    def test_whole_report_is_laid_out_exactly(self, projects: Path) -> None:
        write_mixed_logs(projects)

        lines = run_script(projects, "--window", "all").splitlines()

        # The heading and the closing note are checked by their other words:
        # each holds the product name, which the attribution hook refuses in
        # any file that is written.
        assert lines[0] == ""
        assert lines[1].endswith(" usage — all time")
        assert lines[2:-3] == REPORT_FIGURES.splitlines()
        assert lines[-3] == ""
        assert lines[-2].startswith("  Estimate only: ")
        assert lines[-2].endswith(" logs, list prices, standard cache multipliers.")
        assert lines[-1] == ""

    @pytest.mark.parametrize(
        ("window", "label"),
        [("month", "current calendar month"), ("last30", "last 30 days")],
    )
    def test_heading_names_the_window(
        self, projects: Path, window: str, label: str
    ) -> None:
        printed = run_script(projects, "--window", window)

        assert f" usage — {label}\n" in printed

    def test_models_are_listed_from_the_most_costly_down(self, projects: Path) -> None:
        write_log(
            projects,
            "a.jsonl",
            logged("claude-haiku-4-5", usage(MILLION)),
            logged("claude-opus-4-5", usage(MILLION)),
            logged("claude-sonnet-4-5", usage(MILLION)),
        )

        printed = run_script(projects, "--window", "all")

        listed = [line.split()[0] for line in printed.splitlines() if "claude-" in line]
        assert listed == ["claude-opus-4-5", "claude-sonnet-4-5", "claude-haiku-4-5"]

    def test_usage_worth_more_than_the_plan_is_a_win_for_the_subscription(
        self, projects: Path
    ) -> None:
        write_mixed_logs(projects)

        printed = run_script(projects, "--window", "all", "--plan-cost", "50")

        assert (
            "  Subscription WINS: API would cost $78.40 — 1.6x your $50 plan.\n"
            in printed
        )
        assert "  Max subscription                    $50.00\n" in printed

    def test_usage_worth_exactly_the_plan_is_a_win_for_the_subscription(
        self, projects: Path
    ) -> None:
        write_log(projects, "a.jsonl", logged("claude-opus-4-5", usage(MILLION)))

        printed = run_script(projects, "--window", "all", "--plan-cost", "5")

        assert "Subscription WINS: API would cost $5.00 — 1.0x your $5 plan." in printed

    def test_plan_that_costs_nothing_is_outdone_without_end(
        self, projects: Path
    ) -> None:
        write_log(projects, "a.jsonl", logged("claude-opus-4-5", usage(MILLION)))

        printed = run_script(projects, "--window", "all", "--plan-cost", "0")

        assert "Subscription WINS: API would cost $5.00 — infx your $0 plan." in printed

    def test_no_note_is_printed_when_every_model_has_a_price(
        self, projects: Path
    ) -> None:
        write_log(projects, "a.jsonl", logged("claude-opus-4-5", usage(MILLION)))

        printed = run_script(projects, "--window", "all")

        assert "unpriced" not in printed

    def test_output_that_is_not_a_terminal_gets_no_colour(self, projects: Path) -> None:
        write_mixed_logs(projects)

        assert "\033" not in run_script(projects, "--window", "all")
        assert "\033" not in run_script(projects, "--window", "all", "--no-color")


class TestStartingTheScript:
    """How Python is told to start the script, whatever the script then reports."""

    def test_modules_beside_the_script_are_found_with_its_folder_off_the_import_path(
        self, projects: Path
    ) -> None:
        printed = run_script(
            projects, "--window", "all", "--json", interpreter_options=["-P"]
        )

        assert printed == EMPTY_JSON_REPORT
