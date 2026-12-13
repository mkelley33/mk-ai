"""How a command of this checkout ends: an exit code and the lines that say why.

The commands share this, so that a refusal reads the same from each of them: it
goes to the error stream with exit status 1, and one that lists its reasons has
a heading and one labelled line per reason.
"""

import sys
from collections.abc import Sequence
from dataclasses import dataclass

# The exit codes every command of this checkout ends with.
EXIT_OK = 0
EXIT_REFUSED = 1

# What a reason for a refusal is labelled with.
CONFLICT_LABEL = "conflict"
MISSING_LABEL = "missing"


@dataclass(frozen=True)
class Result:
    """The outcome of one run: an exit code and the lines to report."""

    exit_code: int
    lines: tuple[str, ...]


def refusal(heading: str, label: str, reasons: Sequence[str]) -> tuple[str, ...]:
    """Word a refusal: a heading, then each reason behind its label.

    Args:
        heading: The line that says what was not done.
        label: What kind of reason each one is, such as ``CONFLICT_LABEL``.
        reasons: Why it was not done. One given twice is listed once.

    Returns:
        The lines to report, or none when there is no reason to refuse.
    """
    distinct = tuple(dict.fromkeys(reasons))
    if not distinct:
        return ()
    return (heading, *(f"{label}: {reason}" for reason in distinct))


def print_result(result: Result) -> int:
    """Print the lines of a result and give its exit code.

    Args:
        result: How a run ended.

    Returns:
        The exit code of the result. A successful result is printed to
        standard output; any other goes to the error stream.
    """
    stream = sys.stdout if result.exit_code == EXIT_OK else sys.stderr
    for line in result.lines:
        print(line, file=stream)
    return result.exit_code
