---
name: mk-plag
description: >
  Rewrites content such that it no longer appears to be plagiarized or contain any ambiguous or non-factual content.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-plag
  args: rawContent
---

# fix-plagiarism

Check `rawContent` for web-sourced plagiarism; rewrite/derive any findings so they're no longer recognizable as plagiarized.

Constraints:
- No invented constructs, fabricated facts, or ambiguous content.
- No redundancies or conflicting information.
- Output must be fact-checkable as true.
- Exclude anything that reflects negatively on or discredits the subject.

If `rawContent` contains HTML, output the result as HTML with a copy-to-clipboard button.
