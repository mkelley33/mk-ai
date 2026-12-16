"""Tests that this repository holds and names every companion file it links.

Linking carries a fixed list of companion files. A name on that list that the
repository does not hold stops linking, and one the user agents file never
mentions is linked for no reader, so both are checked against the real files.
"""

import pytest

from linking.agent_homes import COMPANION_FILES, USER_AGENTS_SOURCE
from shared.checkout import DEFAULT_CHECKOUT, SHARED_HOME

AGENTS_FOLDER = DEFAULT_CHECKOUT / SHARED_HOME


@pytest.mark.parametrize("companion", COMPANION_FILES)
def test_companion_file_is_in_this_repository(companion: str) -> None:
    assert (AGENTS_FOLDER / companion).is_file()


@pytest.mark.parametrize("companion", COMPANION_FILES)
def test_user_agents_file_names_the_companion_file(companion: str) -> None:
    user_agents = (AGENTS_FOLDER / USER_AGENTS_SOURCE).read_text()

    assert f"`{companion}`" in user_agents
