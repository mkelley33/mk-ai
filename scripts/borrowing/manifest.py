"""The manifest of a checkout: the file that lists its skill sources.

The manifest is a JSON list with one object per skill source. Reading it checks
every field, so that whatever works with a skill source can trust what it says.
"""

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath

from borrowing.skill_sources import ANY_FOLDER, ManifestError, SkillsEntry, SkillSource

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
        "rename",
    }
)
# A commit is pinned by its full hash: a shorter one could come to name another.
COMMIT_HASH = re.compile(r"[0-9a-f]{40}")
HOME_PREFIX = "~/"
# A skill's name is lowercase words joined by hyphens, as agents expect of it.
SKILL_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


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


def _is_folder_name(name: object) -> bool:
    """Tell whether ``name`` could be the name of one skill folder."""
    return (
        isinstance(name, str)
        and PurePosixPath(name).parts == (name,)
        and ANY_FOLDER not in name
    )


def _exception_names(written: object, where: str) -> tuple[str, ...]:
    """Check a manifest entry's exceptions: a list of skill folder names."""
    if not isinstance(written, list) or not all(
        _is_folder_name(name) for name in written
    ):
        raise ManifestError(
            f"{where}: 'except' must be a list of skill folder names, not {written!r}"
        )
    return tuple(written)


def _renamed_folder(folder: str, where: str) -> str:
    """Check the skill folder name a manifest entry gives a new name to.

    A path is told apart from any other mistake, because the skills beside
    it are written as paths and it is easily written the same way.
    """
    if _is_folder_name(folder):
        return folder
    name = PurePosixPath(folder).name
    if _is_folder_name(name):
        raise ManifestError(
            f"{where}: 'rename': {folder!r} is a path; use the skill folder's "
            f"name, {name!r}"
        )
    raise ManifestError(f"{where}: 'rename': {folder!r} is not a skill folder's name")


def _new_name(name: object, where: str) -> str:
    """Check the name a manifest entry borrows a skill under."""
    if not isinstance(name, str) or not SKILL_NAME.fullmatch(name):
        raise ManifestError(
            f"{where}: 'rename': {name!r} is not a skill name, which is lowercase "
            "letters, digits, and hyphens"
        )
    return name


def _renames(written: object, where: str) -> tuple[tuple[str, str], ...]:
    """Check a manifest entry's renames: skill folder names with new names."""
    if not isinstance(written, dict):
        raise ManifestError(
            f"{where}: 'rename' must map skill folder names to new skill names, "
            f"not {written!r}"
        )
    return tuple(
        (_renamed_folder(folder, where), _new_name(name, where))
        for folder, name in written.items()
    )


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
        renames=_renames(entry.get("rename", {}), where),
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
