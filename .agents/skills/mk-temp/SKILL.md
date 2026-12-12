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

- The skill requires the project name; omitting it will result in an error.
- The org name and the template name are optional and fall back to the defaults described above.
- The new repository is created as private and cloned into the current directory.
- The skill requires the GitHub CLI (`gh`) to be installed and authenticated.
- The skill does not change the generated project's files. Run `/mk-detemp` afterwards to set the credited name and clean up the README.
