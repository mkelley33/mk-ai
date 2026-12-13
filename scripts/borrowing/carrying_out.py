"""Carrying a plan of borrowing out: the one step of a run that changes anything.

Planning only reads. Carrying a plan out writes the ignore file and creates the
links, in that order, so that a run stopped between the two leaves a pattern
that ignores nothing, and never a link that git would pick up. A skill that is
renamed has its skill file changed before its link is created, and the link
under its old name removed after, so that a run stopped part way never leaves
a link whose skill goes by another name, nor a skill without any link.
"""

from borrowing.git_checkouts import Git
from borrowing.ignore_file import IgnoreFileError
from borrowing.plan import Borrowing
from shared.link_plans import create_links


def carry_out(borrowing: Borrowing, git: Git) -> None:
    """Ignore the links of a plan, rename its skills, then create the links.

    The ignore file is written first, and git is then asked whether it
    really ignores every link, so a run that cannot make it do so stops
    before any link exists. Git is never shown a link it does not ignore.

    Args:
        borrowing: What the run decided to do, which must not be refused.
        git: What says which paths git would not ignore.

    Raises:
        IgnoreFileError: If the ignore file cannot be written, or git
            would still not ignore one of the links. No link has been
            created then.
        GitError: If git could not be asked. No link has been created.
        RenameError: If a skill file cannot be changed, in which case no
            link has been created, or a link under an old name cannot be
            removed, in which case every link has.
        LinkError: If a link cannot be created after all. The links
            created before it stay, as do the links under old names.
    """
    borrowing.ignore_file.add(borrowing.to_ignore)
    exposed = git.unignored(borrowing.ignore_file.path.parent, borrowing.patterns)
    if exposed:
        raise IgnoreFileError(
            f"git would still not ignore {', '.join(exposed)}; look for a rule "
            f"that takes them back out, in {borrowing.ignore_file.path} or in "
            "another ignore file"
        )
    for rename in borrowing.rename_plan.renames:
        rename.rename_skill()
    create_links(borrowing.link_plan)
    for rename in borrowing.rename_plan.renames:
        rename.remove_stale_link()
