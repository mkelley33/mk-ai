---
name: mk-usage
description: >-
  Calculate Claude Code token usage and compare the cost of a Claude Max
  subscription against pay-as-you-go API pricing for the same usage. Use this
  skill whenever the user wants to know how much they've spent or used, whether
  their Max plan is "worth it," what their usage would cost on an API key, their
  cost per token, or how to break even on the subscription. That includes phrasings
  like "/mk-usage", "how much am I spending on Claude Code", "is my Max plan paying
  off", "am I getting my money's worth", "what would this cost on the API",
  "show my token usage this month", or "compare subscription vs API". Trigger
  even when the user doesn't name a file or the script, as long as they're asking
  about their own Claude usage, spend, or the tradeoff between the subscription
  and the API. Do NOT trigger for general Anthropic pricing questions unrelated
  to the user's own logs, or for editing code that merely happens to mention
  tokens.
disable-model-invocation: true
allowed-tools: Bash(source:*) Bash(python3:*) Bash(cat:*) Bash(ls:*) Bash(grep:*) Bash(jq:*) Bash(awk:*) Bash(sort:*) Bash(head:*) Bash(tail:*) Bash(date:*) Bash(du:*) Bash(du -h:*) Bash(find:*) Bash(xargs:*) Bash(readlink:*)
---

# /mk-usage: subscription versus API cost comparison

This skill answers one question: **is the user's flat Claude Max subscription
cheaper than paying per token on the API for the work they did?**

It works by reading Claude Code's local usage logs (`~/.claude/projects/**/*.jsonl`),
which record the exact token counts (input, output, cache-write, cache-read) and
model for every API call. The bundled script sums those tokens for a time window,
prices them at current Anthropic API rates, and compares that figure against the
subscription price.

## How to run it

Run the bundled script and show its output to the user. It prints a formatted
terminal report, so there is no separate rendering step. Use the script's directory,
not a hardcoded path:

```bash
python3 "<skill_dir>/scripts/claude_cost.py" [flags]
```

The default invocation answers the common case, which compares the current
calendar month against a Max 5x plan at $100 per month:

```bash
python3 "<skill_dir>/scripts/claude_cost.py"
```

Run it and relay the report. The script needs only the standard library of
Python 3.8 or later, so it works the same whether the user runs it themselves in
a terminal or you run it for them in a Claude session.

## Choosing flags from what the user asked

When the intent is clear, map the user's phrasing to flags instead of asking:

- For "this month", or no time qualifier, use the default, `--window month`. It
  matches the monthly billing cycle, so it is the fairest comparison.
- For "last 30 days", "recently", or "lately", use `--window last30`.
- For "all time", "overall", "since I started", or "every month", use
  `--window all`, which adds a per-month breakdown table.
- For a different plan price, such as $200 for Max 20x or an annual or legacy
  rate, use `--plan-cost <USD>`. The plan price defaults to $100, the Max 5x price.
- For "give me the raw numbers", or when piping to another tool, use `--json`.

There are two other flags. Use `--projects-dir <path>` if the logs are in a
non-standard location. Use `--no-color` to drop color, which the script already
does when its output is not a terminal.

## Interpreting the result for the user

The report ends with a verdict line. When relaying the report, lead with that
verdict in plain language. The user wants to know whether the subscription is
cheaper, not to read the table. Frame the verdict in one of two ways:

- If the API would have been cheaper, the subscription is currently underused.
  Say roughly what fraction of break-even the user reached, because light months
  are normal and one heavy month can reverse the result.
- If the subscription saved money, say by how much and by what multiple, for
  example "the API would have cost 3.2x your subscription".

Say that this is an **estimate**, and say why when it matters. It reflects
only Claude Code logs, not chat or other clients. It uses public list prices, with no
batch or other discounts. It treats prompt caching at standard multipliers. Do
not claim more precision than the estimate has.

## Keeping prices current

API prices change. The rates are in an editable `PRICING` table at the top of
`scripts/pricing.py`, keyed by a substring of the model name. If the user sees an
"unpriced model" note in the output, or says the prices look stale, check
https://platform.claude.com/docs/en/about-claude/pricing and update that table.
The script takes every rate from it.
