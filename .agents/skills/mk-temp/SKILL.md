---
name: mk-temp
description: >-
  Generates a project from a template, using the supplied arguments. The
  first argument is the project name. The second argument is the org name,
  which defaults to the current directory name if not provided. The third
  argument is the template name, which defaults to `next-kitchen-sink` if not
  provided.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-temp
---

# mk-temp

Generate a project from the template that the arguments name.
Run the following command in the current directory: `gh repo create <org-name>/<project-name> --template <org-name>/<template-name> --private --clone` where

- `<project-name>` is the name of the project to create.
- `<org-name>` is the name of the organization. It defaults to the current directory name if not provided.
- `<template-name>` is the name of the template to use. It defaults to `next-kitchen-sink` if not provided.

## Usage

```bash
mk-temp <project-name> <org-name> <template-name>
```

## Examples

```bash
mk-temp "my-project" "braveneworg" "next-kitchen-sink"
mk-temp "another-project" "braveneworg" "next-kitchen-sink"
```

## Notes

- The skill requires the project name. Omitting it is an error.
- The org name and the template name are optional and take the defaults described above.
- The command creates the new repository as private and clones it into the current directory.
- The skill requires the GitHub CLI, `gh`, to be installed and authenticated.
- The skill does not change the generated project's files. Run `/mk-detemp` afterwards to set the credited name and clean up the README.
