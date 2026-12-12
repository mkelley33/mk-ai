---
name: mk-temp
description: >-
  Generates a project from a template from the supplied arguments. The first
  argument should be the project name. The second argument should be the org
  name, it should default to the current directory name if not provided. The
  third argument should be the template name, it should default to
  `next-kitchen-sink` if not provided.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-temp
---

# mk-temp

Generates a project from a template named by the argument provided.
Run the following command in the current directory: `gh repo create <org-name>/<project-name> --template <org-name>/<template-name> --private --clone` where

- `<project-name>` is the name of the project to create.
- `<org-name>` is the name of the organization, it should default to the current directory name if not provided.
- `<template-name>` is the name of the template to use, it should default to `next-kitchen-sink` if not provided.

## Usage

```bash
mk-temp <project-name> <org-name> <template-name>
```

Replace `<org-name>` with the name of the organization, `<project-name>` with the name of the project, and `<template-name>` with the name of the template to use. Run the following command to create the project from the specified template.

## Examples

```bash
mk-temp "my-project" "braveneworg" "next-kitchen-sink"
mk-temp "another-project" "braveneworg" "next-kitchen-sink"
```

## Notes

- The skill will automatically detect and remove common template files in the project.
- It will also set the name of the person to be credited in the project files using the provided argument.
- The skill requires the name of the person to be credited; omitting it will result in an error.
- The skill also requires the project name for the README cleanup; omitting it will result in an error.
