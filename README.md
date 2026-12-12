# mk-ai

A personal collection of instructions and skills for AI coding agents, kept in
one repository so that every agent tool on a machine can share them. The terms
used below are defined in [CONTEXT.md](CONTEXT.md).

## Setup

### 1. Prerequisites

Install [uv](https://docs.astral.sh/uv/). It provides the Python version this
repository pins, so nothing else is needed.

### 2. Install

```bash
git clone https://github.com/mkelley33/mk-ai.git
cd mk-ai
uv sync
```

### 3. Link the agent files

Linking makes this repository's user agents file, its companion file, and its
skills appear in your agent homes as symbolic links. **It affects every project
on your machine, not only this one:** Claude will load this repository's user
agents file as `~/.claude/CLAUDE.md` wherever you work.

```bash
uv run python scripts/link_agent_files.py
```

| Link                                     | Points to                                |
| ---------------------------------------- | ---------------------------------------- |
| `~/.agents/AGENTS.md`                    | `.agents/USER_AGENTS.md` in this repo    |
| `~/.agents/CRITICAL_THINKING_PARTNER.md` | the file of the same name in this repo   |
| `~/.agents/skills`                       | `.agents/skills` in this repo            |
| `~/.claude/CLAUDE.md`                    | `~/.agents/AGENTS.md`                    |
| `~/.claude/CRITICAL_THINKING_PARTNER.md` | `~/.agents/CRITICAL_THINKING_PARTNER.md` |
| `~/.claude/skills/<name>`, one per skill | `~/.agents/skills/<name>`                |

Nothing is copied, so an edit to a file in this repository takes effect
everywhere at once.

### 4. If it reports conflicts

Linking only ever creates links. If a file, a folder, or a link pointing
somewhere else already sits at any of the paths above, the script creates
nothing, lists every conflict, and exits with status 1.

Move or rename each item it lists (for example
`mv ~/.claude/CLAUDE.md ~/.claude/CLAUDE.md.bak`), then run it again.

### 5. Options

| Option          | What it does                                           |
| --------------- | ------------------------------------------------------ |
| `--dry-run`     | Shows what would change without changing anything.     |
| `--unlink`      | Removes the links instead of creating them.            |
| `--home <path>` | Uses `<path>` as the home folder in place of your own. |

`--unlink` removes a path only when it is a link pointing exactly where linking
would point it today. Real files, real folders, and links pointing elsewhere
are left alone and reported.

`--unlink` also removes stale skill links that this script may not have
created: any link directly inside `~/.claude/skills/` that points to
`../../.agents/skills/<name>` and whose target does not exist. Preview them
first with `--unlink --dry-run`.

### 6. When to run it again

- **After adding a skill to this repository**, so Claude gets a link for it.
  Running it again is safe: links already in place are left as they are.
- **Only from the primary checkout.** The script refuses to run from a linked
  git worktree, because its links would break when the worktree is removed. It
  tells you which folder to run it from.
- **After moving this repository**, remove the three `~/.agents` links by hand
  first. They point at the old location, so the script treats them as
  conflicts.

## License

Released under the [MIT License](LICENSE).
