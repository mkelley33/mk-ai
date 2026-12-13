# mk-ai

A personal collection of instructions and skills for AI coding agents, kept in
one repository so that every agent tool on a machine can share them.

## Language

**Project agents file**:
The instructions for agents working inside this repository.
_Avoid_: "AGENTS.md" on its own

**User agents file**:
The cross-project instructions a person wants every agent to follow in every
project.
_Avoid_: Global agents file, user AGENTS.md

**Companion file**:
A file the user agents file tells an agent to read only when a condition is
met.
_Avoid_: Sibling, partner file

**Agent home**:
A directory in a person's home folder where an agent tool looks for
instructions and skills.
_Avoid_: Dotfolder, config dir

**Linking**:
Making this repository's user agents file, companion files, and skills appear
in a person's agent homes without copying them.
_Avoid_: Installing, syncing, setup

**Unlinking**:
Removing from a person's agent homes what linking put there, together with
stale skill entries of the same form whose skill no longer exists.
_Avoid_: Uninstalling, cleanup

**Checkout**:
A copy of a repository on a person's machine, with its files laid out to work
on. There are two kinds: the **primary checkout** of this repository, and the
checkout of a **skill source**, which **borrowing** clones. Where both are in
play, say which one is meant.
_Avoid_: Working copy, local repo

**Primary checkout**:
The **checkout** of this repository that **linking** and **borrowing** run
from: the one that is not a worktree added to another checkout.
_Avoid_: Main checkout, main worktree

**Third-party skill**:
A skill kept in someone else's repository, which appears among this
repository's skills without being tracked here.
_Avoid_: External skill, vendored skill, plugin

**Skill source**:
A repository owned by someone else that this repository takes **third-party
skills** from.
_Avoid_: Upstream, vendor, dependency

**Pinned commit**:
The one commit of a **skill source** that its entry names, which **borrowing**
puts the skill source's **checkout** at before it reads any skill from it.
_Avoid_: Lock, version, ref

**Borrowing**:
Making the **third-party skills** of a **skill source** appear among this
repository's skills without copying them. It is the opposite direction to
**linking**, which carries this repository's skills out to the agent homes.
_Avoid_: Installing, importing, vendoring
