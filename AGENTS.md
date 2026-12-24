# AGENTS.md

Instructions for AI coding agents working in this repository.

## Project overview

This repository manages custom AI agents, reusable `SKILL.md` modules, and
supporting Python automation scripts.

- **Language:** Python 3.14+
- **Package manager:** [uv](https://docs.astral.sh/uv/)

## Commands

Always use `uv` (`uv add`, `uv run`, `uv sync`). Never invoke `pip` or a global
`python` directly.

| Task                  | Command                     |
| --------------------- | --------------------------- |
| Run a script          | `uv run python <script.py>` |
| Format code           | `uv run ruff format .`      |
| Lint and sort imports | `uv run ruff check --fix .` |
| Run tests             | `uv run pytest`             |

## Python standards

Strictly follow PEP 8.

- **Formatting:** 4-space indentation, max line length of 88 characters.
- **Naming:** `snake_case` for functions and variables, `PascalCase` for
  classes, `UPPER_CASE` for constants.
- **Type annotations:** Full PEP 484 type hints on all function signatures and
  return values (e.g. `list[str]`, `str | None`).
- **Modern idioms:**
  - `pathlib.Path` instead of `os.path`
  - f-strings for string formatting
  - Context managers (`with`) for file and network I/O
- **Docstrings:** Concise Google-style docstrings for all modules, classes, and
  public functions.
- **Error handling:** Catch specific exceptions; never use a bare `except:`.
- **Secrets:** Never hardcode API keys or secrets. Load them via `os.environ`
  or `.env`.

## Agent and skill conventions

- **Location:** Store reusable skills in
  `.agents/skills/<skill-name>/SKILL.md`.
- **Frontmatter:** Each `SKILL.md` starts with YAML frontmatter containing
  `name` and a trigger-focused `description`.
- **Size:** Keep `SKILL.md` instructions focused and under 150 lines.
- **Helper scripts:** Place helper Python scripts inside the skill's subfolder
  under `scripts/`.
- **Repo-level tooling:** Place tooling that serves the repository as a whole,
  not one skill, in the root `scripts/` folder, with its tests under `tests/`.
  `scripts/mk_ai.py` is its one entry point. Each command it runs is a package
  beside it (`linking/` for `link`, `borrowing/` for `borrow`), and what the
  commands share is in `shared/`. Add a command as a package registered in
  `mk_ai.py`, not as another script to run.

Expected layout:

```text
.agents/skills/<skill-name>/
├── SKILL.md
└── scripts/
    └── <helper>.py
```

## Quality gate

Before finishing any task, run all three and confirm they pass:

```bash
uv run ruff format .
uv run ruff check .
uv run pytest
```

## Boundaries

Ask for approval before:

- Adding new dependencies (`uv add`)
- Deleting files
- Running `git commit` or `git push`

## Lessons

- **Read what an entry point reaches before running a new test of it.** A test
  written first runs against the code as it stands. A test of a `main` that is
  still wired to the real home folder, the shipped manifest, or the network
  uses them: one such run cloned four real repositories into a temp folder.
  Make the first failing run one that cannot reach real state, for example by
  passing an option the entry point does not accept yet.
- **Order two changes so that a failure between them leaves the harmless
  half.** A step that created links and then wrote the patterns ignoring them
  left unignored links behind when the write failed. Written the other way
  round, the worst a failure leaves is a pattern that ignores nothing. Decide
  the order by asking what remains if the second change never happens.
- **Follow a relative path from the folder it belongs to, and test it from
  another working folder.** `Path.resolve()` follows a relative path from the
  folder the program was started in. A link's relative target was compared
  that way, so whether a link counted as in place depended on where the script
  was run, and every test passed because none used a relative target. A test
  of a rule about paths changes the working folder first.
- **Search for the new name before a rename, in every scope that will use
  it.** A helper that lost its leading underscore to be imported elsewhere
  took a name its own caller already gave a local variable, so the call
  reached the variable, a tuple, instead of the function. Renaming by pattern
  cannot see that; only the tests did. Look the new name up first, and pick
  another if it is taken.
- **Leave a line the attribution hook refuses where it is, and work around it
  in the open.** The hook refuses any write that holds the product name of the
  coding agent, even inside a string that a script prints, as the usage report
  of `mk-usage` does. A test of that report was refused for quoting its
  heading. Assert such a line by its other words, and when the module that
  holds it is split, move the rest out and keep that line in place. Never
  respell the name to get it past the hook.
- **Make a refusal name the one value at fault and the form it should take.**
  The manifest takes paths under `skills` and folder names under `rename`, and
  a `rename` written with paths was refused by printing the whole mapping and
  the general rule. Nothing said which key was wrong or that a path was the
  trouble. Where two neighbouring fields take different forms, expect one to
  be written like the other: check each value on its own, and say what to
  write instead.
- **Put the version beside every claim in an agents file that a release can
  change.** `NEXTJS.md` first said that caching was opt-in, and named
  `updateTag`, with no version, though the stack it serves admits releases
  where `fetch` caches by default and that function does not exist. Review
  caught it. A rule read in every project meets every version of the tool:
  say which version a behaviour starts at, or send the reader to the
  installed version's documentation.
- **Check what a word does before cutting it from a rule.** A style pass over
  the agents files dropped "clearly" from two rules as an idle adverb, turned
  "no ambiguous content" into "add no ambiguous content", and wrote "network
  responses" for "network". Each sentence read better, and each allowed
  something the old one did not. Only a review that read old against new
  found them. After rewording a rule, read both versions as the agent that
  must obey them, and keep every word that sets a threshold or a scope. A
  comma can set a scope as well. A later pass over the skill files dropped
  the one before "in addition to the diagrams listed below", and the phrase
  then qualified one verb instead of the whole instruction.
- **After changing what a skill produces or where it writes, search for every
  other sentence that states it.** `mk-instructions` was changed to hand its
  diagrams to `mk-diagrams`, which writes to another folder. The step was
  updated, and the description, the opening paragraph, a later bullet, and
  the README row still described the old output. Review caught all four.
  Search the skill file and the README for the old folder and the old
  product before calling the change done.
- **Fetch the remote main before moving work off a local main.** Uncommitted
  changes on a local main that was eight commits behind were moved to a new
  branch and committed there. Two of the three commits repeated a fix the
  remote main already had, and nothing showed it until the pull request was
  about to open. The branch had to be rebuilt from the remote main. Before
  branching, fetch, and compare each pending change with the remote main's
  copy of its file.
