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

Everything below runs through one script, `scripts/mk_ai.py`, which takes the
name of a command, `link` or `borrow`, followed by that command's options.
`uv run python scripts/mk_ai.py --help` lists the commands, and `--help` after
a command lists its options.

### 3. Link the agent files

Linking makes this repository's user agents file, its companion files, and its
skills appear in your agent homes as symbolic links. **It affects every project
on your machine, not only this one:** Claude will load this repository's user
agents file as `~/.claude/CLAUDE.md` wherever you work.

```bash
uv run python scripts/mk_ai.py link
```

| Link                                       | Points to                             |
| ------------------------------------------ | ------------------------------------- |
| `~/.agents/AGENTS.md`                      | `.agents/USER_AGENTS.md` in this repo |
| `~/.agents/<file>`, one per companion file | `.agents/<file>` in this repo         |
| `~/.agents/skills`                         | `.agents/skills` in this repo         |
| `~/.claude/CLAUDE.md`                      | `~/.agents/AGENTS.md`                 |
| `~/.claude/<file>`, one per companion file | `~/.agents/<file>`                    |
| `~/.claude/skills/<name>`, one per skill   | `~/.agents/skills/<name>`             |

The companion files are the ones the user agents file tells an agent to read
only when a condition is met: `CRITICAL_THINKING_PARTNER.md`, and the language
and framework rules in `TYPESCRIPT.md`, `REACT.md`, `NEXTJS.md`, and
`PYTHON.md`.

Nothing is copied, so an edit to a file in this repository takes effect
everywhere at once.

### 4. If it reports conflicts

Linking only ever creates links. If a file, a folder, or a link pointing
somewhere else already sits at any of the paths above, the script creates
nothing, lists every conflict, and exits with status 1.

Move or rename each item it lists (for example
`mv ~/.claude/CLAUDE.md ~/.claude/CLAUDE.md.bak`), then run it again.

If a link cannot be created although nothing is in its way, for example
because a folder may not be written to, the script names the link and exits
with status 1. The links it created before that one are kept, so running it
again finishes the job.

### 5. Options

| Option          | What it does                                           |
| --------------- | ------------------------------------------------------ |
| `--dry-run`     | Shows what would change without changing anything.     |
| `--unlink`      | Removes the links instead of creating them.            |
| `--home <path>` | Uses `<path>` as the home folder in place of your own. |

`--unlink` removes a path only when it is a link that stores exactly what
linking would write there today. Real files, real folders, links leading
elsewhere, and a link you made by hand to the same place under another
spelling are left alone and reported.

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
- **After moving this repository**, remove every link directly inside
  `~/.agents` by hand first. They point at the old location, so the script
  treats them as conflicts.

## Third-party skills

Borrowing makes skills kept in other people's repositories appear among this
repository's skills without copying them here. Each of those repositories is a
skill source, listed in
[scripts/third-party-skills.json](scripts/third-party-skills.json):

```json
[
  {
    "name": "matt-pocock",
    "description": "Matt Pocock's engineering skills",
    "repository": "https://github.com/mattpocock/skills.git",
    "branch": "main",
    "commit": "8497ce434abe59d36dc159ef47d46b4f84912c4f",
    "checkout": "~/projects/foss/matt-pocock-skills",
    "skills": ["skills/engineering/*"]
  }
]
```

| Field         | What it holds                                                                                                                   |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `name`        | A label for the skill source, shown in the output. No two may share one.                                                        |
| `description` | An optional note for whoever reads the file.                                                                                    |
| `repository`  | The URL to clone.                                                                                                               |
| `branch`      | The branch to clone.                                                                                                            |
| `commit`      | The commit the checkout is pinned to, as its full 40-character hash.                                                            |
| `checkout`    | The folder the clone lives in: an absolute path, or one starting with `~/` for your home folder.                                |
| `skills`      | Paths inside the checkout: a skill folder, or `<folder>/*` for every skill folder directly inside a folder.                     |
| `except`      | Optional names of skill folders to leave out of what `skills` finds, for example a skill another skill source already provides. |
| `rename`      | Optional new names for skills, as `{"<skill folder name>": "<new name>"}`: the folder's name as in `except`, not its path.      |

A skill folder is one holding a `SKILL.md`, or a `SKILL_DISABLED.md` so that a
skill you disabled stays borrowed and `/mk-enable-skills` can bring it back.
Anything else a `<folder>/*` entry finds, such as a README, is skipped.

```bash
uv run python scripts/mk_ai.py borrow
```

It works through the skill sources in order, numbering each one as a step:

1. **Clones** the repository into its checkout when that folder does not exist,
   fetching only the latest commit of the branch. Git's own progress meter
   shows while it runs, followed by how long the clone took. A checkout that
   already exists is never pulled.
2. **Switches** the checkout to its pinned commit when it is at another one,
   fetching that commit from the repository if the checkout lacks it. No
   branch is moved: the commit is checked out on its own. A checkout already
   at its pinned commit is left exactly as it is, whatever branch it is on.
   Changes you have not committed are kept, and a switch that would overwrite
   one stops the run. The one exception is the skill file of a skill listed
   under `rename`: it is put back as its commit has it before the switch, so
   anything else you changed in that file is lost.
3. **Links** each skill folder at `.agents/skills/<folder name>`, printing the
   full path of the link and of the folder it points to. The skills linked are
   the ones the pinned commit holds.
4. **Ignores** each link by adding it to `.gitignore`, because a link to a path
   on your machine would be broken for anyone else. It does this before it
   creates the links, and keeps every line the file already has.

To take a newer version of a skill source, change its `commit` and run the
script again.

To borrow a skill under another name, list it under `rename` in its skill
source, for example `"rename": {"tdd": "pstack-tdd"}`, and run the script
again. The skill is named by its folder's name, `tdd`, even where `skills`
finds it by a path such as `pstack/skills/*`; a path there is refused with the
name to use. The new name is lowercase letters, digits, and hyphens. It then:

- links the skill at `.agents/skills/pstack-tdd` and ignores that path;
- changes the `name:` line in the front matter of the skill's `SKILL.md` (or
  `SKILL_DISABLED.md`) inside the skill source's checkout, which leaves that
  checkout with a change git reports as not committed;
- removes the link `.agents/skills/tdd` if it led to the same skill folder,
  after the new link exists. A link there that leads anywhere else is left
  alone, and so is its line in `.gitignore`.

A skill file with no `name:` line in its front matter stops the run before
anything is linked. A name under `rename` that no borrowed skill folder has
is reported, since it is most likely misspelt. Taking a name out of `rename`
again does not undo the rename: put the `name:` line back yourself and remove
the link. After a rename, `scripts/mk_ai.py link` gives Claude a link under
the new name; the one it had under the old name is left dangling until
`link --unlink` removes it.

Its last lines give the number of skills borrowed, the total elapsed time, and
the command for the next step; a dry run ends with the elapsed time alone, and
so does a run that was stopped. Borrowed skills reach `~/.agents/skills` at
once; run `scripts/mk_ai.py link` again so Claude gets a link for each one
too.

Running it again is safe: what is already cloned, linked, and ignored is left
alone and reported as such.

- **If it reports conflicts.** A checkout folder that holds something other
  than a clone of its repository stops the run before anything is cloned. A
  path in `.agents/skills/` that already holds a file, a folder, or a link
  pointing somewhere else stops it before any link is created, as do two skill
  sources offering a skill of the same name, and a `skills` entry that matches
  no skill folder. Whatever of this can be seen before cloning stops the run
  before anything is cloned or switched. What a skill source holds cannot be
  seen until its checkout is at its pinned commit, so a problem only that
  reveals stops the run after the clone or the switch. It lists everything in the way that it can see, a `.gitignore` it
  cannot use included, and exits with status 1. A skill of this repository is
  never replaced. To settle a clash between two skill sources, name the skill
  under `except` in the one that should not provide it; the run reports it as
  left out. A name under `except` that no skill folder has is reported as
  well, since it is most likely misspelt.
- **If a checkout cannot be switched**, nothing is linked and it exits with
  status 1. That is a pinned commit the repository does not have, or a change
  you have not committed that the switch would overwrite. The checkout stays
  at the commit it was at.
- **If `.gitignore` cannot be used**, nothing is linked and it exits with
  status 1. That is a `.gitignore` it cannot read or write, or a link that git
  would still not ignore once its pattern is there, because a later `!` line
  or another ignore file takes it back out. It asks git itself before it
  creates a link, so the spelling of such a rule does not matter. The patterns
  it has added by then stay in `.gitignore`, where they do no harm.
- **If a clone fails**, nothing is linked and it exits with status 1.
  Checkouts cloned before the failure are kept, so the next run carries on
  from there.
- **If a link cannot be created or a folder of skills cannot be listed**,
  because the folder may not be written to or read, it says what it could not
  use and exits with status 1. The same goes for git when it cannot be run.
  What was already cloned, added to `.gitignore`, and linked is kept, so the
  next run finishes the job.
- **`--dry-run`** shows what would change without changing anything. It cannot
  list the skills of a skill source that is not cloned yet, and it does not
  ask git whether the links would be ignored, so of the rules that take a
  link back out it notices only a `!` line spelled exactly like the pattern.
- **`--home <path>`** uses `<path>` as the home folder in place of your own,
  which is what a leading `~/` in a `checkout` stands for.
- **Only from the primary checkout.** Like linking, it refuses to run from a
  linked git worktree, where no agent home would see the links.
- **To update a skill source**, pull in its checkout yourself. To get its full
  history, run `git fetch --unshallow` there.

## Skills

Each skill lives in `.agents/skills/<name>/SKILL.md` and, once linked, is
invoked by typing its name as a slash command. Most run only when you ask for
them; the ones marked "automatically" may also be invoked by the agent when
your request matches what they do.

| Skill                  | Arguments                        | Runs                        | What it does                                                                                                                                                                                                                                                                                                                                                                                                                |
| ---------------------- | -------------------------------- | --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/mk-blog-blurb`       | `<url>`                          | On request                  | Writes a social media blurb for the blog post at the given URL, suitable for LinkedIn, Facebook, Twitter, and Bluesky. Keeps it under 280 characters, matches the post's tone, and includes a link to the post and relevant tags.                                                                                                                                                                                           |
| `/mk-commit`           |                                  | On request                  | Generates a commit message for the current changes with `/mk-commit-message`, then commits those changes using that message.                                                                                                                                                                                                                                                                                                |
| `/mk-commit-message`   |                                  | On request or automatically | Writes a commit message for the staged, unstaged, and untracked changes: a type-prefixed subject with a gitmoji, plus a body explaining what changed and why. Follows the repository's own commit conventions where it finds them, presents the message ready to paste into a shell, stages the changes if they are not yet staged, and never commits.                                                                      |
| `/mk-conflicts`        |                                  | On request or automatically | Resolves Git merge and rebase conflicts plan-first. Categorizes every conflicted file, presents a resolution plan for approval, then shows both sides of each conflict with numbered options and applies only the one you choose. Regenerates lock files and other generated files instead of hand-merging them, backs up deleted-modified files, then checks for leftover markers, runs the tests, and commits the result. |
| `/mk-current-branch`   |                                  | On request or automatically | Keeps all work in the currently checked out branch instead of creating a worktree or switching branches, overriding any standing instruction to start work in a new worktree. On the main branch it instead moves uncommitted changes to a new branch, or starts a new worktree when there are none.                                                                                                                        |
| `/mk-db-fast`          | `[goal or constraint]`           | On request                  | Speeds up slow database queries by reading their query plans, adding or changing indexes, and fetching only the columns and rows each query needs. Aims for each query to finish in under 200 ms, flags any query that takes more than 400 ms as slow, and prints the new query plan and performance metrics of each slow query it optimizes.                                                                               |
| `/mk-dependabot`       |                                  | On request                  | Fixes the repository's Dependabot vulnerability alerts on a `chore/fix-dependabot-vulnerabilities` branch off the latest main, creating it or, if it exists, merging main into it. Updates each flagged dependency to the latest non-vulnerable version with only the code changes that requires, runs lint, format, type check, and tests, then opens a pull request with `/mk-pr`.                                        |
| `/mk-detemp`           | `<credited name> <project name>` | On request                  | Finishes a project generated from a template. Sets the credited name throughout the project files, cleans up the README under the given project name, and removes the init-template script and other common template files.                                                                                                                                                                                                 |
| `/mk-diagrams`         | `[prompt]`                       | On request or by hand-off   | Generates Mermaid architecture diagrams of the system (frontend, backend, sequence, and user workflows) in `docs/architectural-diagrams/`, each rendered to a landscape PDF page in high-contrast grayscale. The accompanying markdown has a table of contents and explains each diagram, the decision behind it, and its trade-offs. Also runs when `/mk-instructions` hands off to it.                                    |
| `/mk-disable-skills`   | `<skill names>`                  | On request                  | Disables the skills named in a comma-separated list by renaming each one's `SKILL.md` to `SKILL_DISABLED.md`. Follows a symlinked skill to the actual file and renames it there.                                                                                                                                                                                                                                            |
| `/mk-enable-skills`    | `<skill names>`                  | On request                  | Enables the skills named in a comma-separated list by renaming each one's `SKILL_DISABLED.md` back to `SKILL.md`. Follows a symlinked skill to the actual file and renames it there.                                                                                                                                                                                                                                        |
| `/mk-instructions`     | `[base branch]`                  | On request                  | Generates a developer guide for the current branch's changes against a base branch (`main` by default), written to `docs/instructions/`. Covers the change inventory, prerequisites, environment variables, setup, running and verifying the feature, teardown, architecture, and troubleshooting, using real commands and paths from the code, with a Mermaid setup guide as a PDF and diagrams from `/mk-diagrams`.       |
| `/mk-jsdocs`           |                                  | On request                  | Adds JSDoc comments to every interface, class, function, and method, public or private, that lacks an accurate one. Each gets a one-sentence summary plus `@param`, `@returns`, and other tags such as `@throws` and `@example` where they apply, describing intent instead of repeating TypeScript types. Changes comments only, never code, and preserves existing comments.                                              |
| `/mk-lic`              | `<license type> <credited name>` | On request                  | Generates the project's license file, or updates an existing one, for the given license type (for example MIT, Apache-2.0, or GPL-3.0) and credited name. Detects the other project files the license applies to and updates them as well.                                                                                                                                                                                  |
| `/mk-main-to-worktree` |                                  | On request                  | Branches off main into a new worktree, carries main's unstaged changes over to it, and fixes any failing tests. Asks before changing any non-test code.                                                                                                                                                                                                                                                                     |
| `/mk-plag`             | `<content>`                      | On request                  | Checks the content for plagiarism from web sources and rewrites any findings so they are no longer recognizable as plagiarized. The result is fact-checkable, with nothing fabricated, ambiguous, redundant, or conflicting, and nothing that discredits the subject. HTML input comes back as HTML with a copy-to-clipboard button.                                                                                        |
| `/mk-pr`               |                                  | On request or automatically | Generates a pull request title and description from the current branch's commits and diff against `main`, or another base branch you name. The title follows Conventional Commits with a gitmoji, and the description has a plain-language summary and a grouped list of changes. Then pushes the branch and opens the pull request with `gh`.                                                                              |
| `/mk-prompt`           | `<prompt>`                       | On request                  | Rewrites a prompt draft to use as few tokens as possible while preserving every constraint and output requirement, and without adding new ones. Prints the result with approximate before-and-after token counts and copies it to the clipboard.                                                                                                                                                                            |
| `/mk-sym`              | `<source> <target>`              | On request                  | Creates a symbolic link at the target path pointing to the existing source file or directory. A source ending in `/` is treated as a directory, and one ending in `/*` as all the files within that directory. If the target already exists, asks for confirmation before unlinking and replacing it. Adds the symlink to `.gitignore` so git does not track it.                                                            |
| `/mk-temp`             | `<project> [org] [template]`     | On request                  | Creates a private GitHub repository from a template repository with `gh repo create` and clones it into the current directory. The org defaults to the current directory name and the template to `next-kitchen-sink`.                                                                                                                                                                                                      |
| `/mk-usage`            |                                  | On request                  | Reads Claude Code's local usage logs, totals the tokens used in a time window (the current month by default, or the last 30 days, or all time), and prices them at API list rates. Compares that against the subscription price ($100 a month by default) and reports which is cheaper and by how much. The result is an estimate: it covers Claude Code usage only and ignores discounts.                                  |
| `/mk-what-worktree`    |                                  | On request                  | Reports the path of the Git worktree the agent is currently working in.                                                                                                                                                                                                                                                                                                                                                     |

## License

Released under the [MIT License](LICENSE).
