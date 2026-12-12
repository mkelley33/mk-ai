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

## Skills

Each skill lives in `.agents/skills/<name>/SKILL.md` and, once linked, is
invoked by typing its name as a slash command. Most run only when you ask for
them; the ones marked "automatically" may also be invoked by the agent when
your request matches what they do.

| Skill                  | Arguments                        | Runs                        | What it does                                                                                                                                                                                                                                                                                                                                                                                                                |
| ---------------------- | -------------------------------- | --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/mk-blog-blurb`       | `<url>`                          | On request                  | Writes a social media blurb for the blog post at the given URL, suitable for LinkedIn, Facebook, Twitter, and Bluesky. Keeps it under 280 characters, matches the post's tone, and includes a link to the post and relevant tags.                                                                                                                                                                                           |
| `/mk-commit-message`   |                                  | On request                  | Writes a commit message for the staged, unstaged, and untracked changes: a type-prefixed subject with a gitmoji, plus a body explaining what changed and why. Follows the repository's own commit conventions where it finds them, presents the message ready to paste into a shell, stages the changes if they are not yet staged, and never commits.                                                                      |
| `/mk-commit`           |                                  | On request or automatically | Generates a commit message for the current changes with `/mk-commit-message`, then commits those changes using that message.                                                                                                                                                                                                                                                                                                |
| `/mk-conflicts`        |                                  | On request or automatically | Resolves Git merge and rebase conflicts plan-first. Categorizes every conflicted file, presents a resolution plan for approval, then shows both sides of each conflict with numbered options and applies only the one you choose. Regenerates lock files and other generated files instead of hand-merging them, backs up deleted-modified files, then checks for leftover markers, runs the tests, and commits the result. |
| `/mk-current-branch`   |                                  | On request or automatically | Keeps all work in the currently checked out branch instead of creating a worktree or switching branches. Overrides any standing instruction to start work in a new worktree.                                                                                                                                                                                                                                                |
| `/mk-dependabot`       |                                  | On request                  | Fixes the repository's Dependabot vulnerability alerts on a `chore/fix-dependabot-vulnerabilities` branch off the latest main, creating it or, if it exists, merging main into it. Updates each flagged dependency to the latest non-vulnerable version with only the code changes that requires, runs lint, format, type check, and tests, then opens a pull request with `/mk-pr`.                                        |
| `/mk-detemp`           | `<credited name> <project name>` | On request                  | Finishes a project generated from a template. Sets the credited name throughout the project files, cleans up the README under the given project name, and removes the init-template script and other common template files.                                                                                                                                                                                                 |
| `/mk-diagrams`         | `[prompt]`                       | On request                  | Generates Mermaid architecture diagrams of the system (frontend, backend, sequence, and user workflows) in `docs/architectural-diagrams/`, each rendered to a landscape PDF page in high-contrast grayscale. The accompanying markdown has a table of contents and explains each diagram, the decision behind it, and its trade-offs.                                                                                       |
| `/mk-disable-skills`   | `<skill names>`                  | On request                  | Disables the skills named in a comma-separated list by renaming each one's `SKILL.md` to `SKILL_DISABLED.md`. Follows a symlinked skill to the actual file and renames it there.                                                                                                                                                                                                                                            |
| `/mk-enable-skills`    | `<skill names>`                  | On request                  | Enables the skills named in a comma-separated list by renaming each one's `SKILL_DISABLED.md` back to `SKILL.md`. Follows a symlinked skill to the actual file and renames it there.                                                                                                                                                                                                                                        |
| `/mk-instructions`     | `[base branch]`                  | On request                  | Generates a developer guide for the current branch's changes against a base branch (`main` by default), written to `docs/instructions/`. Covers the change inventory, prerequisites, environment variables, setup, running and verifying the feature, teardown, architecture, and troubleshooting, using real commands and paths from the code, with Mermaid diagrams rendered to PDF alongside it.                         |
| `/mk-jsdocs`           |                                  | On request                  | Adds JSDoc comments to every interface, class, function, and method, public or private, that lacks an accurate one. Each gets a one-sentence summary plus `@param`, `@returns`, and other tags such as `@throws` and `@example` where they apply, describing intent instead of repeating TypeScript types. Changes comments only, never code, and preserves existing comments.                                              |
| `/mk-lic`              | `<license type> <credited name>` | On request                  | Generates the project's license file, or updates an existing one, for the given license type (for example MIT, Apache-2.0, or GPL-3.0) and credited name. Detects the other project files the license applies to and updates them as well.                                                                                                                                                                                  |
| `/mk-main-to-worktree` |                                  | On request                  | Branches off main into a new worktree, carries main's unstaged changes over to it, and fixes any failing tests. Asks before changing any non-test code.                                                                                                                                                                                                                                                                     |
| `/mk-plag`             | `<content>`                      | On request                  | Checks the content for plagiarism from web sources and rewrites any findings so they are no longer recognizable as plagiarized. The result is fact-checkable, with nothing fabricated, ambiguous, redundant, or conflicting, and nothing that discredits the subject. HTML input comes back as HTML with a copy-to-clipboard button.                                                                                        |
| `/mk-pr`               |                                  | On request or automatically | Generates a pull request title and description from the current branch's commits and diff against `main`, or another base branch you name. The title follows Conventional Commits with a gitmoji, and the description has a plain-language summary and a grouped list of changes. Then pushes the branch and opens the pull request with `gh`.                                                                              |
| `/mk-prompt`           | `<prompt>`                       | On request                  | Rewrites a prompt draft to use as few tokens as possible while preserving every constraint and output requirement, and without adding new ones. Prints the result with approximate before-and-after token counts and copies it to the clipboard.                                                                                                                                                                            |
| `/mk-sym`              | `<source> <target>`              | On request                  | Creates a symbolic link at the target path pointing to the existing source file or directory. If the target already exists, asks for confirmation before unlinking and replacing it.                                                                                                                                                                                                                                        |
| `/mk-temp`             | `<project> [org] [template]`     | On request                  | Creates a private GitHub repository from a template repository with `gh repo create` and clones it into the current directory. The org defaults to the current directory name and the template to `next-kitchen-sink`.                                                                                                                                                                                                      |
| `/mk-usage`            |                                  | On request                  | Reads Claude Code's local usage logs, totals the tokens used in a time window (the current month by default, or the last 30 days, or all time), and prices them at API list rates. Compares that against the subscription price ($100 a month by default) and reports which is cheaper and by how much. The result is an estimate: it covers Claude Code usage only and ignores discounts.                                  |
| `/mk-what-worktree`    |                                  | On request                  | Reports the path of the Git worktree the agent is currently working in.                                                                                                                                                                                                                                                                                                                                                     |

## License

Released under the [MIT License](LICENSE).
