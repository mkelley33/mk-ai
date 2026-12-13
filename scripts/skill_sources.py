"""The skill sources a checkout borrows from, as its manifest lists them.

The manifest is a JSON list with one object per skill source. Reading it checks
every field, so that whatever works with a skill source can trust what it says.
"""

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Self

# Where a checkout keeps its list of skill sources.
MANIFEST = Path("scripts") / "third-party-skills.json"
MANIFEST_FIELDS = frozenset(
    {
        "name",
        "description",
        "repository",
        "branch",
        "commit",
        "checkout",
        "skills",
        "except",
    }
)
# A commit is pinned by its full hash: a shorter one could come to name another.
COMMIT_HASH = re.compile(r"[0-9a-f]{40}")
HOME_PREFIX = "~/"
ANY_FOLDER = "*"


class ManifestError(ValueError):
    """The list of skill sources cannot be used as written."""


@dataclass(frozen=True)
class SkillsEntry:
    """One entry of a skill source's skills: a skill folder, or all in a folder.

    Attributes:
        written: The skills entry as the manifest wrote it, used in reports.
        folder: A path inside the checkout: the skill folder itself, or the
            folder whose skill folders are meant.
        every_folder_inside: Whether it stands for each skill folder
            directly inside ``folder``, not for ``folder`` itself.
    """

    written: str
    folder: PurePosixPath
    every_folder_inside: bool

    @classmethod
    def parse(cls, written: object) -> Self:
        """Read a skills entry: a folder inside the checkout, or ``folder/*``.

        Args:
            written: The skills entry as the manifest wrote it.

        Returns:
            The skills entry, knowing which of the two kinds it is.

        Raises:
            ManifestError: If it is not a path that stays inside the checkout,
                or has a star anywhere but as its whole last part.
        """
        if not isinstance(written, str):
            raise ManifestError(f"{written!r} is not a path inside the checkout")
        path = PurePosixPath(written)
        if not path.parts or path.is_absolute() or ".." in path.parts:
            raise ManifestError(f"{written!r} is not a path inside the checkout")
        every_folder_inside = path.name == ANY_FOLDER
        folder = path.parent if every_folder_inside else path
        if ANY_FOLDER in str(folder):
            raise ManifestError(f"{written!r} may only end in '/{ANY_FOLDER}'")
        return cls(written, folder, every_folder_inside)


@dataclass(frozen=True)
class SkillSource:
    """A third-party repository, and which of its folders are skills to borrow.

    Attributes:
        name: The label the skill source is reported under.
        repository: The URL its checkout is cloned from.
        branch: The branch to clone.
        commit: The full hash of the commit its checkout is pinned to.
        checkout: The folder its clone lives in.
        skills: Which folders of the checkout are the skills to borrow.
        exceptions: Names of skill folders to leave out of what ``skills``
            matches.
    """

    name: str
    repository: str
    branch: str
    commit: str
    checkout: Path
    skills: tuple[SkillsEntry, ...]
    exceptions: tuple[str, ...] = ()


def _required_text(entry: Mapping[str, object], field: str, where: str) -> str:
    """Read a field of a manifest entry that must be a non-empty string."""
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ManifestError(f"{where}: {field!r} must be a non-empty string")
    return value


def _pinned_commit(entry: Mapping[str, object], where: str) -> str:
    """Read the commit a manifest entry pins its skill source to."""
    value = entry.get("commit")
    if not isinstance(value, str) or not COMMIT_HASH.fullmatch(value):
        raise ManifestError(
            f"{where}: 'commit' must be a full 40-character commit hash in "
            f"lowercase, not {value!r}"
        )
    return value


def _checkout_path(written: str, home: Path, where: str) -> Path:
    """Turn a manifest entry's checkout into an absolute path under ``home``."""
    if written.startswith(HOME_PREFIX):
        return home / written.removeprefix(HOME_PREFIX)
    path = Path(written)
    if not path.is_absolute():
        raise ManifestError(
            f"{where}: 'checkout' must be an absolute path or start with "
            f"{HOME_PREFIX!r}, not {written!r}"
        )
    return path


def _skills_entries(written: Sequence[object], where: str) -> tuple[SkillsEntry, ...]:
    """Read a manifest entry's skills, naming the entry in any complaint."""
    try:
        return tuple(SkillsEntry.parse(skills_entry) for skills_entry in written)
    except ManifestError as error:
        raise ManifestError(f"{where}: {error}") from error


def _exception_names(written: object, where: str) -> tuple[str, ...]:
    """Check a manifest entry's exceptions: a list of skill folder names."""
    if not isinstance(written, list) or not all(
        isinstance(name, str)
        and PurePosixPath(name).parts == (name,)
        and ANY_FOLDER not in name
        for name in written
    ):
        raise ManifestError(
            f"{where}: 'except' must be a list of skill folder names, not {written!r}"
        )
    return tuple(written)


def _skill_source(entry: object, position: int, home: Path) -> SkillSource:
    """Check one manifest entry and turn it into a skill source."""
    where = f"entry {position}"
    if not isinstance(entry, dict):
        raise ManifestError(f"{where} must be an object")
    unknown = sorted(set(entry) - MANIFEST_FIELDS)
    if unknown:
        raise ManifestError(
            f"{where} has an unknown field {unknown[0]!r}; "
            f"the fields are {', '.join(sorted(MANIFEST_FIELDS))}"
        )
    if not isinstance(entry.get("description", ""), str):
        raise ManifestError(f"{where}: 'description' must be a string")
    skills = entry.get("skills")
    if not isinstance(skills, list) or not skills:
        raise ManifestError(f"{where}: 'skills' must be a non-empty list of paths")
    return SkillSource(
        name=_required_text(entry, "name", where),
        repository=_required_text(entry, "repository", where),
        branch=_required_text(entry, "branch", where),
        commit=_pinned_commit(entry, where),
        checkout=_checkout_path(_required_text(entry, "checkout", where), home, where),
        skills=_skills_entries(skills, where),
        exceptions=_exception_names(entry.get("except", []), where),
    )


def parse_manifest(text: str, home: Path) -> tuple[SkillSource, ...]:
    """Read the skill sources out of the text of a manifest.

    Args:
        text: The manifest: a JSON list with one object per skill source.
        home: The person's home folder, which a leading ``~/`` in a checkout
            stands for.

    Returns:
        The skill sources, in the order the manifest lists them.

    Raises:
        ManifestError: If the text is not JSON, or an entry has an unknown,
            missing, or malformed field, or two entries share a name.
    """
    try:
        entries = json.loads(text)
    except json.JSONDecodeError as error:
        raise ManifestError(f"it is not valid JSON: {error}") from error
    if not isinstance(entries, list):
        raise ManifestError("it must be a list of skill sources")
    sources = tuple(
        _skill_source(entry, position, home)
        for position, entry in enumerate(entries, start=1)
    )
    names = [source.name for source in sources]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise ManifestError(
            "more than one skill source is named "
            + ", ".join(repr(name) for name in repeated)
        )
    return sources
