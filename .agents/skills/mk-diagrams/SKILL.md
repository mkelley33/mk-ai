---
name: mk-diagrams
description: Generate architectural diagrams (frontend, backend, sequence, user workflows) and accompanying markdown documentation, rendered to landscape PDFs. Use ONLY when the user explicitly requests architecture diagrams or this skill by name. Do not invoke automatically.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-diagrams
  args: rawPrompt
---

# Architecture Documentation Generator

Generate architectural diagrams and accompanying markdown documentation for the system, output as PDFs. If `rawPrompt` is supplied, cover what it asks for as well.

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `rawPrompt` | no | `focus on the checkout flow` |

`rawPrompt` is optional. If supplied, treat it as additional instructions on what to diagram or emphasize, on top of the diagrams listed below. If omitted, document the system as a whole. Do not prompt for it.

## Output

- Write all files to `docs/architectural-diagrams/` (project root).
- Diagrams: Mermaid syntax. Documentation: standard markdown.
- Render each diagram to a PDF page in **landscape** orientation.

## Diagrams to produce

1. Frontend architecture
2. Backend architecture
3. System sequence diagrams
4. Higher-level user workflows (how users interact with the system and how components cooperate to support each flow — keep simple but informative)

Prefer UML or the most appropriate diagram type for each concept.

## Diagram requirements

- **Grayscale only** — black/white, high contrast, legible for low-vision users.
- No text smaller than 10px.
- **Legibility is the top priority and must never be sacrificed.** Prefer one diagram per page; if a diagram cannot remain legible on a single landscape page, split it across pages and clearly mark where it continues. Never shrink text, compress spacing, or reduce contrast to force a fit.

## Documentation requirements

- Start with a **table of contents** linking to each section. Each section describes a diagram and links to it.
- Per diagram: brief description, how it fits the overall architecture, and the **reasoning behind the architectural decision** it illustrates — including trade-offs, benefits, and drawbacks for context.
- Include relevant code snippets/examples that clarify concepts or implementation.
- Clear, concise, jargon-free language; accessible to developers of any experience level.
- No text smaller than 12px.
- Organize for easy navigation and clear component relationships.

## Links

- Link to `CLAUDE.md` where relevant.
- Include external links to official docs/resources that add context to the decisions explained.