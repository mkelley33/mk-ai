---
name: mk-prompt
description: >
  Rewrites a raw prompt draft supplied by the user into a token-efficient, optimized version.
  Invoke ONLY when the user explicitly asks to generate, optimize, improve, or rewrite a prompt
  AND supplies actual prompt text as input. Do NOT trigger on general questions about prompting,
  prompt engineering theory, or requests to explain prompt techniques. Trigger on:
  "/mk-prompt [prompt]", "optimize this prompt: [prompt]",
  "make this prompt more token-efficient: [prompt]", or when the user passes a prompt draft
  and asks for a tighter version. Always use this skill when the user wants a finished,
  copy-paste-ready system or task prompt.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-prompt
  args: rawPrompt
---

# mk-prompt

Rewrite the supplied prompt draft to be as token-efficient as possible, print the result,
and copy it to the clipboard. You, the model, do the optimization in your own turn,
with no API call, no key, and no network.

---

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `rawPrompt` | yes | The user's draft prompt text |

If no prompt text is supplied, ask for it before proceeding.

---

## Optimization rules

Rewrite the supplied prompt to minimize tokens while preserving all intent, constraints,
and output requirements:

- Remove filler words, redundant phrasing, and unnecessary politeness.
- Use imperative voice and tight sentence structure.
- Preserve every behavioral constraint and output format requirement exactly.
- Do not add new requirements or change semantics.
- Prefer noun phrases over relative clauses.
- Collapse 3 or more constraints into a bulleted list.
- Replace "You should always…" with "Always…".
- Strip "Please", "Note that", "It is important to".
- Merge sentences expressing the same constraint.

Output ONLY the rewritten prompt, with no explanation, no preamble, and no markdown fences inside it.

---

## Steps (follow in order)

1. Read `rawPrompt` from the user's input.
2. Rewrite it yourself, applying the Optimization rules above. Do not call any external API.
3. Print the result block that the Output format section describes.
4. Copy the optimized prompt to the clipboard, as the Clipboard section describes.
5. Do **not** echo or repeat the original prompt in your reply.

---

## Output format

Print this block:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  OPTIMIZED PROMPT
  Original: ~N tokens  ->  Optimized: ~M tokens  (saved ~K, X%)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

<optimized prompt text>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

Approximate each token count as ceil(charCount / 4), for both the original and the optimized prompt.

Also emit the optimized prompt as a standalone fenced code block in your chat reply so the
user can select and copy it manually.

---

## Clipboard

Pipe the optimized prompt to the clipboard with bash. Try the commands below in order and use
the first that exists. Write the optimized text to a temp file first to avoid shell-escaping
issues with multi-line prompts:

```bash
# macOS
cat /tmp/optimized-prompt.txt | pbcopy && echo "Copied to clipboard"

# Linux (xclip)
cat /tmp/optimized-prompt.txt | xclip -selection clipboard && echo "Copied to clipboard"

# Linux (xsel)
cat /tmp/optimized-prompt.txt | xsel --clipboard --input && echo "Copied to clipboard"
```

Try pbcopy first, then xclip, then xsel. If none is available, skip the copy and tell
the user to copy from the fenced block above.
