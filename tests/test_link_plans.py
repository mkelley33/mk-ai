"""Tests for planning and creating symbolic links all together or not at all."""

from pathlib import Path

import pytest

from shared.link_plans import LinkError, create_links, plan_links
from shared.links import Link

REFUSAL_HEADING = "Nothing was linked. Move these out of the way and run it again:"


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """A folder for links to point at."""
    folder = tmp_path / "source"
    folder.mkdir()
    return folder


@pytest.fixture
def place(tmp_path: Path) -> Path:
    """An empty folder for links to live in."""
    folder = tmp_path / "place"
    folder.mkdir()
    return folder


class TestPlanning:
    """Working out what creating links would do."""

    def test_planning_creates_nothing(self, place: Path, source: Path) -> None:
        plan_links([Link(place / "a", source)])

        assert list(place.iterdir()) == []

    def test_free_destinations_have_no_conflicts(
        self, place: Path, source: Path
    ) -> None:
        plan = plan_links([Link(place / "a", source), Link(place / "b", source)])

        assert plan.conflicts == ()
        assert plan.refusal == ()

    def test_link_listed_twice_is_planned_once(self, place: Path, source: Path) -> None:
        link = Link(place / "a", source)

        plan = plan_links([link, link])

        assert plan.links == (link,)

    def test_links_keep_the_order_they_were_asked_for_in(
        self, place: Path, source: Path
    ) -> None:
        links = (Link(place / "b", source), Link(place / "a", source))

        assert plan_links(links).links == links

    def test_no_links_is_a_plan_with_nothing_to_do(self) -> None:
        plan = plan_links([])

        assert plan.links == ()
        assert plan.conflicts == ()
        assert plan.lines(dry_run=False) == ()


class TestConflicts:
    """Destinations that already hold something else."""

    def test_file_at_the_destination_is_a_conflict(
        self, place: Path, source: Path
    ) -> None:
        (place / "a").write_text("mine\n")

        plan = plan_links([Link(place / "a", source)])

        assert plan.conflicts == (f"{place / 'a'} is a file",)

    def test_folder_at_the_destination_is_a_conflict(
        self, place: Path, source: Path
    ) -> None:
        (place / "a").mkdir()

        plan = plan_links([Link(place / "a", source)])

        assert plan.conflicts == (f"{place / 'a'} is a directory",)

    def test_link_to_somewhere_else_is_a_conflict(
        self, place: Path, source: Path, tmp_path: Path
    ) -> None:
        elsewhere = tmp_path / "elsewhere"
        (place / "a").symlink_to(elsewhere)

        plan = plan_links([Link(place / "a", source)])

        assert plan.conflicts == (f"{place / 'a'} is a link to {elsewhere}",)

    def test_link_to_somewhere_else_spelled_relatively_is_a_conflict(
        self, place: Path, source: Path, tmp_path: Path
    ) -> None:
        (tmp_path / "elsewhere").mkdir()
        (place / "a").symlink_to(Path("..") / "elsewhere")

        plan = plan_links([Link(place / "a", source)])

        assert plan.conflicts == (f"{place / 'a'} is a link to ../elsewhere",)

    def test_relative_target_is_not_followed_from_the_working_folder(
        self, place: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        working_folder = tmp_path / "elsewhere" / "deep"
        working_folder.mkdir(parents=True)
        unrelated = tmp_path / "elsewhere" / "source"
        unrelated.mkdir()
        (place / "a").symlink_to(unrelated)
        monkeypatch.chdir(working_folder)

        plan = plan_links([Link(place / "a", Path("..") / "source")])

        assert plan.conflicts == (f"{place / 'a'} is a link to {unrelated}",)

    def test_file_where_a_folder_above_the_destination_belongs_is_a_conflict(
        self, place: Path, source: Path
    ) -> None:
        (place / "file").write_text("mine\n")

        plan = plan_links([Link(place / "file" / "a", source)])

        assert plan.conflicts == (f"{place / 'file'} is not a directory",)

    def test_one_blocker_of_two_links_is_reported_once(
        self, place: Path, source: Path
    ) -> None:
        (place / "file").write_text("mine\n")

        plan = plan_links(
            [Link(place / "file" / "a", source), Link(place / "file" / "b", source)]
        )

        assert plan.conflicts == (f"{place / 'file'} is not a directory",)

    def test_two_targets_for_one_destination_is_a_conflict(
        self, place: Path, source: Path, tmp_path: Path
    ) -> None:
        other = tmp_path / "other"

        plan = plan_links([Link(place / "a", source), Link(place / "a", other)])

        assert plan.conflicts == (
            f"{place / 'a'} cannot link to both {source} and {other}",
        )

    def test_refusal_is_a_heading_and_one_line_per_conflict(
        self, place: Path, source: Path
    ) -> None:
        (place / "a").write_text("mine\n")
        (place / "b").mkdir()

        plan = plan_links([Link(place / "a", source), Link(place / "b", source)])

        assert plan.refusal == (
            REFUSAL_HEADING,
            f"conflict: {place / 'a'} is a file",
            f"conflict: {place / 'b'} is a directory",
        )


class TestLinksInPlace:
    """Recognising a link that already leads where it should."""

    def test_link_spelled_relatively_to_its_target_is_in_place(
        self, place: Path, source: Path
    ) -> None:
        (place / "a").symlink_to(Path("..") / "source")

        plan = plan_links([Link(place / "a", source)])

        assert plan.conflicts == ()
        assert plan.lines(dry_run=False) == (
            f"already linked: {place / 'a'} -> {source}",
        )

    def test_link_that_reaches_its_target_through_another_link_is_in_place(
        self, place: Path, source: Path, tmp_path: Path
    ) -> None:
        (tmp_path / "alias").symlink_to(source)
        (place / "a").symlink_to(tmp_path / "alias")

        plan = plan_links([Link(place / "a", source)])

        assert plan.conflicts == ()

    def test_link_in_place_under_another_spelling_is_left_as_it_was_made(
        self, place: Path, source: Path
    ) -> None:
        (place / "a").symlink_to(Path("..") / "source")

        create_links(plan_links([Link(place / "a", source)]))

        assert (place / "a").readlink() == Path("..") / "source"

    def test_relative_target_is_followed_from_the_folder_of_its_link(
        self,
        place: Path,
        source: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        working_folder = tmp_path / "elsewhere" / "deep"
        working_folder.mkdir(parents=True)
        (place / "a").symlink_to(source)
        monkeypatch.chdir(working_folder)

        plan = plan_links([Link(place / "a", Path("..") / "source")])

        assert plan.conflicts == ()
        assert plan.lines(dry_run=False) == (
            f"already linked: {place / 'a'} -> ../source",
        )

    def test_link_to_a_target_that_is_gone_is_still_in_place(
        self, place: Path, tmp_path: Path
    ) -> None:
        (place / "a").symlink_to(Path("..") / "gone")

        plan = plan_links([Link(place / "a", tmp_path / "gone")])

        assert plan.conflicts == ()


class TestCreating:
    """Carrying out a plan."""

    def test_each_missing_link_is_created_storing_its_target(
        self, place: Path, source: Path
    ) -> None:
        plan = plan_links([Link(place / "a", source), Link(place / "b", source)])

        create_links(plan)

        assert (place / "a").readlink() == source
        assert (place / "b").readlink() == source

    def test_missing_folders_above_a_link_are_created(
        self, place: Path, source: Path
    ) -> None:
        plan = plan_links([Link(place / "deep" / "er" / "a", source)])

        create_links(plan)

        assert (place / "deep" / "er" / "a").readlink() == source

    def test_link_already_in_place_is_left_as_it_is(
        self, place: Path, source: Path
    ) -> None:
        link = Link(place / "a", source)
        create_links(plan_links([link]))

        create_links(plan_links([link]))

        assert (place / "a").readlink() == source

    def test_plan_with_a_conflict_creates_nothing(
        self, place: Path, source: Path
    ) -> None:
        (place / "b").write_text("mine\n")
        plan = plan_links([Link(place / "a", source), Link(place / "b", source)])

        with pytest.raises(ValueError, match="conflict"):
            create_links(plan)

        assert not (place / "a").is_symlink()


class TestReporting:
    """The line a plan gives for each link."""

    def test_created_link_is_reported_with_both_full_paths(
        self, place: Path, source: Path
    ) -> None:
        plan = plan_links([Link(place / "a", source)])

        assert plan.lines(dry_run=False) == (f"linked: {place / 'a'} -> {source}",)

    def test_dry_run_reports_what_would_be_linked(
        self, place: Path, source: Path
    ) -> None:
        plan = plan_links([Link(place / "a", source)])

        assert plan.lines(dry_run=True) == (f"would link: {place / 'a'} -> {source}",)

    @pytest.mark.parametrize("dry_run", [False, True])
    def test_link_already_in_place_is_reported_as_such(
        self, place: Path, source: Path, dry_run: bool
    ) -> None:
        link = Link(place / "a", source)
        create_links(plan_links([link]))

        plan = plan_links([link])

        assert plan.lines(dry_run=dry_run) == (
            f"already linked: {place / 'a'} -> {source}",
        )


class TestFailingToCreate:
    """A link that cannot be created after all."""

    def test_link_that_cannot_be_created_is_named_in_the_error(
        self, place: Path, source: Path
    ) -> None:
        plan = plan_links([Link(place / "a", source)])
        place.chmod(0o555)

        try:
            with pytest.raises(LinkError, match=str(place / "a")):
                create_links(plan)
        finally:
            place.chmod(0o755)

    def test_link_whose_folder_cannot_be_created_is_named_in_the_error(
        self, place: Path, source: Path
    ) -> None:
        plan = plan_links([Link(place / "new" / "a", source)])
        place.chmod(0o555)

        try:
            with pytest.raises(LinkError, match=str(place / "new" / "a")):
                create_links(plan)
        finally:
            place.chmod(0o755)
