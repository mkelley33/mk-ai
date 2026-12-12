---
name: mk-usage
description: >-
  Calculate Claude Code token usage and compare the cost of a Claude Max
  subscription against pay-as-you-go API pricing for the same usage. Use this
  skill whenever the user wants to know how much they've spent or used, whether
  their Max plan is "worth it," what their usage would cost on an API key, their
  cost per token, or how to break even on the subscription — including phrasings
  like "/mk-usage", "how much am I spending on Claude Code", "is my Max plan paying
  off", "am I getting my money's worth", "what would this cost on the API",
  "show my token usage this month", or "compare subscription vs API". Trigger
  even when the user doesn't name a file or the script, as long as they're asking
  about their own Claude usage, spend, or the subscription-vs-API tradeoff. Do
  NOT trigger for general Anthropic pricing questions unrelated to the user's own
  logs, or for editing code that merely happens to mention tokens.
disable-model-invocation: true
allowed-tools: Bash(source:*), Bash(python3:*), Bash(cat:*), Bash(ls:*), Bash(grep:*), Bash(jq:*), Bash(awk:*), Bash(sort:*), Bash(head:*), Bash(tail:*), Bash(date:*), Bash(du:*), Bash(du -h:*), Bash(find:*), Bash(xargs:*), Bash(readlink:*),
---

# /mk-usage — Subscription vs. API cost comparison

This skill answers one question: **is the user's flat Claude Max subscription a
better deal than paying per-token on the API for the work they actually did?**

It works by reading Claude Code's local usage logs (`~/.claude/projects/**/*.jsonl`),
which record the exact token counts (input, output, cache-write, cache-read) and
model for every API call. The bundled script sums those tokens for a time window,
prices them at current Anthropic API rates, and compares that figure against the
subscription price.

## How to run it

Run the bundled script and show its output to the user. It prints a formatted
terminal report — there's no separate rendering step. Use the script's directory,
not a hardcoded path:

```bash
python3 "<skill_dir>/scripts/claude_cost.py" [flags]
```

The default invocation answers the common case (current calendar month vs. a
$100/mo Max 5x plan):

```bash
python3 "<skill_dir>/scripts/claude_cost.py"
```

Run it and relay the report. The script needs nothing beyond Python 3.8+ standard
library, so it works the same whether the user runs it themselves in a terminal
or you run it for them in a Claude session.

## Choosing flags from what the user asked

Map the user's phrasing to flags rather than asking when the intent is clear:

- **"this month" / no time qualifier** → default (`--window month`). Lines up with
  the monthly billing cycle, so it's the fairest comparison.
- **"last 30 days" / "recently" / "lately"** → `--window last30`.
- **"all time" / "overall" / "since I started" / "every month"** → `--window all`
  (adds a per-month breakdown table).
- **A different plan price** (e.g. Max 20x is $200, or an annual/legacy rate) →
  `--plan-cost <USD>`. The plan defaults to $100 (Max 5x).
- **"give me the raw numbers" / piping to another tool** → `--json`.

Other flags: `--projects-dir <path>` if logs live somewhere non-standard, and
`--no-color` (the script already drops color automatically when output isn't a
terminal).

## Interpreting the result for the user

The report ends with a verdict line. When relaying it, lead with that verdict in
plain language — the user cares whether the subscription is winning, not the
table. Two framings worth surfacing:

- If the API would have been cheaper, the subscription is currently *underused*;
  it's worth noting roughly what fraction of break-even they hit, because casual
  months are normal and one heavy month can flip the math.
- If the subscription saved money, say by how much and the multiple (e.g. "the API
  would have cost 3.2x your subscription").

Be honest that this is an **estimate**, and say why when it matters: it reflects
only Claude Code logs (not chat or other clients), uses public list prices (no
batch or other discounts), and treats prompt caching at standard multipliers. Do
not oversell precision.

## Keeping prices current

API prices change. The rates live in an editable `PRICING` table at the top of
`scripts/claude_cost.py`, keyed by model-name substring. If the user sees an
"unpriced model" note in the output, or mentions prices look stale, check
https://platform.claude.com/docs/en/about-claude/pricing and update that table —
that's the single source of truth for the script's math.
