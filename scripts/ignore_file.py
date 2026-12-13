"""The ignore file of a checkout, and the borrowed skills it keeps out of git.

Borrowed skills are links that git must not track. Each gets one pattern, and
the patterns are kept together in one commented block. The file is only ever
added to: every line it already has stays as it is.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from checkout import SHARED_HOME, SKILLS_FOLDER

IGNORE_FILE = ".gitignore"
NEGATION = "!"
IGNORED_SKILLS_PREFIX = f"{SHARED_HOME}/{SKILLS_FOLDER}/"
IGNORE_TITLE = "# Locally symlinked third-party skills"
IGNORE_HEADER = (
    f"{IGNORE_TITLE} (no trailing slash: a symlink is not a",
    "# directory to git, so a `dir/` pattern would not match it)",
)


class IgnoreFileError(RuntimeError):
    """The ignore file cannot be read, written, or made to ignore a link."""


def _rules(text: str) -> tuple[str, ...]:
    """List the lines of an ignore file's text, bare of line endings and spaces.

    Only a line feed ends a line, as in git: a form feed stays inside its line.
    """
    return tuple(line.strip() for line in text.split("\n"))


def _missing_patterns(text: str, patterns: Sequence[str]) -> tuple[str, ...]:
    """List the patterns that the text of an ignore file does not hold yet."""
    present = set(_rules(text))
    return tuple(
        pattern for pattern in dict.fromkeys(patterns) if pattern not in present
    )


def _no_longer_ignored(text: str, patterns: Sequence[str]) -> tuple[str, ...]:
    """List the patterns that a later ``!`` line of the text stops ignoring.

    The last line about a path decides, as in git, so a pattern that sits
    above such a line ignores nothing.
    """
    last = {rule: index for index, rule in enumerate(_rules(text))}
    return tuple(
        pattern
        for pattern in dict.fromkeys(patterns)
        if last.get(f"{NEGATION}{pattern}", -1) > last.get(pattern, -1)
    )


def _block_end(lines: Sequence[str]) -> int | None:
    """Find the line after the block of borrowed skills, or ``None`` without one.

    The block is the title this script writes and what follows it at once, up
    to its last borrowed skill; a comment between two borrowed skills is part
    of it. A block with no borrowed skill yet is the header alone. A comment
    after the last borrowed skill starts something of the person's own, and a
    rule of theirs under the skills folder anywhere else in the file is not
    part of the block either.
    """
    rules = [line.strip() for line in lines]
    title = next(
        (index for index, rule in enumerate(rules) if rule.startswith(IGNORE_TITLE)),
        None,
    )
    if title is None:
        return None
    end = title + 1
    while end < len(rules) and rules[end] in IGNORE_HEADER:
        end += 1
    for index in range(end, len(rules)):
        if rules[index].startswith(IGNORED_SKILLS_PREFIX):
            end = index + 1
        elif not rules[index].startswith("#"):
            break
    return end


def _ignore_text_with(text: str, patterns: Sequence[str]) -> str:
    """Add ignore patterns for borrowed skills to the text of an ignore file.

    Each missing pattern goes at the end of the block of borrowed skills, or
    in a new block at the end when the text has none. Every line the text has
    is kept as it is, and what is added ends its lines the way the text does.
    Text that already holds every pattern is returned as it is.
    """
    missing = _missing_patterns(text, patterns)
    if not missing:
        return text
    line_end = "\r" if "\r\n" in text else ""
    if text and not text.endswith("\n"):
        text = f"{text}{line_end}\n"
    lines = text.split("\n")[:-1]
    added = [f"{pattern}{line_end}" for pattern in missing]
    block_end = _block_end(lines)
    if block_end is None:
        separator = [line_end] if lines and lines[-1].strip() else []
        header = [f"{line}{line_end}" for line in IGNORE_HEADER]
        updated = [*lines, *separator, *header, *added]
    else:
        updated = [*lines[:block_end], *added, *lines[block_end:]]
    return "".join(f"{line}\n" for line in updated)


@dataclass(frozen=True)
class IgnoreFile:
    """The file that tells git which paths of a checkout to leave untracked.

    Borrowing only ever adds to it: one pattern per borrowed skill, kept
    together in one commented block.

    Attributes:
        path: Where the file is. It need not exist yet.
    """

    path: Path

    def _text(self) -> str:
        """Read the file, taking a file that does not exist as empty.

        Line endings are read as they are, so that they can be kept.
        """
        if not self.path.exists() and not self.path.is_symlink():
            return ""
        try:
            return self.path.read_text(encoding="utf-8", newline="")
        except UnicodeDecodeError as error:
            raise IgnoreFileError(f"{self.path} is not UTF-8 text") from error
        except OSError as error:
            raise IgnoreFileError(
                f"{self.path} cannot be read: {error.strerror}"
            ) from error

    def _missing_from(self, text: str, patterns: Sequence[str]) -> tuple[str, ...]:
        """List the patterns ``text`` lacks, refusing any it would stop ignoring.

        What counts is the text as it would be once the missing patterns are
        added: a ``!`` line above where a pattern goes does no harm, and one
        below it takes the pattern back out.
        """
        missing = _missing_patterns(text, patterns)
        unignored = _no_longer_ignored(_ignore_text_with(text, missing), patterns)
        if unignored:
            lines = ", ".join(f"{NEGATION}{pattern}" for pattern in unignored)
            raise IgnoreFileError(
                f"{self.path} stops ignoring what would be linked, with: {lines}"
            )
        return missing

    def missing(self, patterns: Sequence[str]) -> tuple[str, ...]:
        """List the patterns the file does not hold yet, without changing it.

        Args:
            patterns: The patterns it should hold.

        Returns:
            Those it lacks, each once, in the order asked.

        Raises:
            IgnoreFileError: If the file cannot be read, or a later ``!`` line
                of it stops ignoring one of the patterns.
        """
        return self._missing_from(self._text(), patterns)

    def add(self, patterns: Sequence[str]) -> None:
        """Add each pattern the file does not hold yet, creating it if need be.

        A pattern it already holds is left where it is, so adding the same
        patterns twice changes nothing the second time.

        Args:
            patterns: The patterns it should hold.

        Raises:
            IgnoreFileError: If the file cannot be read or written, or a later
                ``!`` line of it stops ignoring one of the patterns. The file
                is then left as it was.
        """
        text = self._text()
        missing = self._missing_from(text, patterns)
        if not missing:
            return
        try:
            self.path.write_text(
                _ignore_text_with(text, missing), encoding="utf-8", newline=""
            )
        except OSError as error:
            raise IgnoreFileError(
                f"{self.path} cannot be written: {error.strerror}"
            ) from error
