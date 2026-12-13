"""Tests for reading skill sources out of a manifest."""

import json
from pathlib import Path, PurePosixPath

import pytest

from borrowing.manifest import MANIFEST, parse_manifest
from borrowing.skill_sources import ManifestError, SkillsEntry, SkillSource
from shared.checkout import DEFAULT_CHECKOUT

ARCHIFY_URL = "git@example.com:someone/archify.git"
ARCHIFY_COMMIT = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """A home folder for checkouts to sit under. Reading creates nothing in it."""
    return tmp_path / "home"


class TestParsingTheManifest:
    """Reading the list of skill sources."""

    def entry(self, **changes: object) -> dict[str, object]:
        """Build a valid manifest entry, with ``changes`` applied."""
        return {
            "name": "archify",
            "description": "Diagrams",
            "repository": ARCHIFY_URL,
            "branch": "main",
            "commit": ARCHIFY_COMMIT,
            "checkout": "~/foss/archify-skills",
            "skills": ["archify"],
        } | changes

    def test_entry_becomes_a_skill_source(self, home: Path) -> None:
        sources = parse_manifest(json.dumps([self.entry()]), home)

        assert sources == (
            SkillSource(
                name="archify",
                repository=ARCHIFY_URL,
                branch="main",
                commit=ARCHIFY_COMMIT,
                checkout=home / "foss" / "archify-skills",
                skills=(
                    SkillsEntry(
                        "archify", PurePosixPath("archify"), every_folder_inside=False
                    ),
                ),
            ),
        )

    def test_entry_ending_in_a_star_means_every_skill_folder_inside(
        self, home: Path
    ) -> None:
        entry = self.entry(skills=["skills/engineering/*"])

        sources = parse_manifest(json.dumps([entry]), home)

        assert sources[0].skills == (
            SkillsEntry(
                "skills/engineering/*",
                PurePosixPath("skills/engineering"),
                every_folder_inside=True,
            ),
        )

    def test_lone_star_means_every_skill_folder_at_the_checkout_root(
        self, home: Path
    ) -> None:
        sources = parse_manifest(json.dumps([self.entry(skills=["*"])]), home)

        assert sources[0].skills == (
            SkillsEntry("*", PurePosixPath("."), every_folder_inside=True),
        )

    def test_absolute_checkout_is_kept_as_written(
        self, home: Path, tmp_path: Path
    ) -> None:
        elsewhere = tmp_path / "elsewhere"

        sources = parse_manifest(
            json.dumps([self.entry(checkout=str(elsewhere))]), home
        )

        assert sources[0].checkout == elsewhere

    def test_except_names_the_skill_folders_to_leave_out(self, home: Path) -> None:
        entry = self.entry(**{"except": ["tdd", "why"]})

        sources = parse_manifest(json.dumps([entry]), home)

        assert sources[0].exceptions == ("tdd", "why")

    def test_entry_without_except_leaves_nothing_out(self, home: Path) -> None:
        sources = parse_manifest(json.dumps([self.entry()]), home)

        assert sources[0].exceptions == ()

    def test_rename_gives_skill_folders_the_names_to_borrow_them_under(
        self, home: Path
    ) -> None:
        entry = self.entry(rename={"tdd": "pstack-tdd", "why": "why-2"})

        sources = parse_manifest(json.dumps([entry]), home)

        assert sources[0].renames == (("tdd", "pstack-tdd"), ("why", "why-2"))

    def test_path_to_rename_is_rejected_with_the_folder_name_to_use(
        self, home: Path
    ) -> None:
        entry = self.entry(rename={"pstack/skills/tdd": "tdd-pstack"})

        with pytest.raises(ManifestError) as refused:
            parse_manifest(json.dumps([entry]), home)

        assert str(refused.value) == (
            "entry 1: 'rename': 'pstack/skills/tdd' is a path; use the skill "
            "folder's name, 'tdd'"
        )

    def test_rejected_new_name_says_what_a_skill_name_may_hold(
        self, home: Path
    ) -> None:
        entry = self.entry(rename={"tdd": "My TDD"})

        with pytest.raises(ManifestError, match="lowercase letters, digits, and"):
            parse_manifest(json.dumps([entry]), home)

    def test_entry_without_rename_renames_nothing(self, home: Path) -> None:
        sources = parse_manifest(json.dumps([self.entry()]), home)

        assert sources[0].renames == ()

    def test_description_is_optional(self, home: Path) -> None:
        entry = self.entry()
        del entry["description"]

        assert len(parse_manifest(json.dumps([entry]), home)) == 1

    def test_empty_manifest_has_no_skill_sources(self, home: Path) -> None:
        assert parse_manifest("[]", home) == ()

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("{not json", "not valid JSON"),
            ('{"name": "archify"}', "must be a list"),
            ('["archify"]', "must be an object"),
        ],
    )
    def test_malformed_manifest_is_rejected(
        self, home: Path, text: str, expected: str
    ) -> None:
        with pytest.raises(ManifestError, match=expected):
            parse_manifest(text, home)

    @pytest.mark.parametrize(
        ("changes", "expected"),
        [
            ({"target": ".agents/skills/archify"}, "unknown field 'target'"),
            ({"name": ""}, "'name' must be a non-empty string"),
            ({"repository": 7}, "'repository' must be a non-empty string"),
            ({"branch": None}, "'branch' must be a non-empty string"),
            ({"commit": 7}, "'commit' must be a full 40-character commit hash"),
            ({"commit": "main"}, "'commit' must be a full 40-character commit hash"),
            ({"commit": "0123456"}, "'commit' must be a full 40-character commit"),
            ({"commit": "A" * 40}, "'commit' must be a full 40-character commit hash"),
            ({"commit": "0" * 41}, "'commit' must be a full 40-character commit hash"),
            ({"description": 7}, "'description' must be a string"),
            ({"checkout": "foss/archify"}, "'checkout' must be an absolute path"),
            ({"skills": []}, "'skills' must be a non-empty list"),
            ({"skills": "archify"}, "'skills' must be a non-empty list"),
            ({"skills": [""]}, "is not a path inside the checkout"),
            ({"skills": ["/etc"]}, "is not a path inside the checkout"),
            ({"skills": ["../other"]}, "is not a path inside the checkout"),
            ({"skills": ["skills/*/tdd"]}, "may only end in '/\\*'"),
            ({"skills": ["skills/eng*"]}, "may only end in '/\\*'"),
            ({"except": "tdd"}, "'except' must be a list of skill folder names"),
            ({"except": [7]}, "'except' must be a list of skill folder names"),
            ({"except": [""]}, "'except' must be a list of skill folder names"),
            ({"except": ["a/tdd"]}, "'except' must be a list of skill folder names"),
            ({"except": ["*"]}, "'except' must be a list of skill folder names"),
            ({"rename": ["tdd"]}, "'rename' must map skill folder names"),
            ({"rename": {"*": "b"}}, "'rename': '\\*' is not a skill folder's name"),
            ({"rename": {"": "b"}}, "'rename': '' is not a skill folder's name"),
            ({"rename": {"tdd": 7}}, "'rename': 7 is not a skill name"),
            ({"rename": {"tdd": ""}}, "'rename': '' is not a skill name"),
            ({"rename": {"tdd": "a/b"}}, "'rename': 'a/b' is not a skill name"),
            ({"rename": {"tdd": "My TDD"}}, "'rename': 'My TDD' is not a skill name"),
        ],
    )
    def test_invalid_entry_is_rejected(
        self, home: Path, changes: dict[str, object], expected: str
    ) -> None:
        with pytest.raises(ManifestError, match=expected):
            parse_manifest(json.dumps([self.entry(**changes)]), home)

    def test_missing_field_is_rejected(self, home: Path) -> None:
        entry = self.entry()
        del entry["repository"]

        with pytest.raises(ManifestError, match="'repository' must be a non-empty"):
            parse_manifest(json.dumps([entry]), home)

    def test_entry_without_a_commit_is_rejected(self, home: Path) -> None:
        entry = self.entry()
        del entry["commit"]

        with pytest.raises(ManifestError, match="'commit' must be a full 40-char"):
            parse_manifest(json.dumps([entry]), home)

    def test_error_names_the_entry(self, home: Path) -> None:
        entries = [self.entry(), self.entry(name="second", skills=[])]

        with pytest.raises(ManifestError, match="entry 2"):
            parse_manifest(json.dumps(entries), home)

    def test_two_sources_with_one_name_are_rejected(self, home: Path) -> None:
        entries = [self.entry(), self.entry()]

        with pytest.raises(ManifestError, match="more than one.*'archify'"):
            parse_manifest(json.dumps(entries), home)


def test_manifest_shipped_with_the_repository_can_be_used(home: Path) -> None:
    sources = parse_manifest((DEFAULT_CHECKOUT / MANIFEST).read_text(), home)

    assert sources
    assert all(source.checkout.is_relative_to(home) for source in sources)
