---
name: mk-plag
description: >
  Rewrites content so that it no longer appears to be plagiarized and holds no ambiguous or non-factual content.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-plag
  args: rawContent
---

# fix-plagiarism

Check `rawContent` for plagiarism of web sources. Rewrite each plagiarized passage so that it is no longer recognizable as plagiarized.

Constraints:
- The output holds no invented constructs, fabricated facts, or ambiguous content.
- The output holds no redundancies or conflicting information.
- A reader must be able to fact-check the output as true.
- Exclude anything that reflects negatively on or discredits the subject.

If `rawContent` contains HTML, output the result as HTML with a copy-to-clipboard button.
