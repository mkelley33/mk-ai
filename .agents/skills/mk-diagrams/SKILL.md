---
name: mk-diagrams
description: Generate architectural diagrams (frontend, backend, sequence, user workflows) and accompanying markdown documentation, rendered to landscape PDFs. Use ONLY when the user explicitly requests architecture diagrams or this skill by name. Do not invoke automatically.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-diagrams
  args: rawPrompt
---

# Architecture documentation generator

Generate architectural diagrams and accompanying markdown documentation for the system, output as PDFs. If `rawPrompt` is supplied, cover what it asks for as well.

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `rawPrompt` | no | `focus on the checkout flow` |

`rawPrompt` is optional. If supplied, treat it as additional instructions on what to diagram or emphasize, in addition to the diagrams listed below. If omitted, document the system as a whole. Do not prompt for it.

## Output

- Write all files to `docs/architectural-diagrams/` under the project root.
- Write the diagrams in Mermaid syntax and the documentation in standard markdown.
- Render each diagram to a PDF page in **landscape** orientation.

## Diagrams to produce

1. Frontend architecture
2. Backend architecture
3. System sequence diagrams
4. Higher-level user workflows. Show how users interact with the system and how components cooperate to support each workflow. Keep these simple but informative.

Prefer UML or the most appropriate diagram type for each concept.

## Diagram requirements

- **Use grayscale only.** Diagrams are black and white, high contrast, and legible for low-vision users.
- Use no text smaller than 10px.
- **Legibility is the top priority, and nothing overrides it.** Prefer one diagram per page. If a diagram cannot stay legible on a single landscape page, split it across pages and mark where it continues. Never shrink text, compress spacing, or reduce contrast to make a diagram fit.

## Documentation requirements

- Start with a **table of contents** linking to each section. Each section describes a diagram and links to it.
- For each diagram, give a brief description, say how it fits the overall architecture, and explain the **reasoning behind the architectural decision** it illustrates, including the trade-offs, benefits, and drawbacks.
- Include relevant code snippets and examples that clarify a concept or the implementation.
- Write in clear, concise language without jargon, so that developers of any experience level can follow it.
- Use no text smaller than 12px.
- Organize the documentation so that it is easy to navigate and the relationships between components are clear.

## Links

- Link to `CLAUDE.md` where relevant.
- Link to official documentation and other external resources that add context to the decisions explained.
