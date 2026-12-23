---
name: mk-detemp
description: Update the name of the person to be credited in the project files using the first argument. Clean up the README file, giving it the second argument as the project name.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-detemp
---

# mk-detemp

Update the name of the person to be credited in the project files, and clean up the README file with the given project name. Remove the init-template script if it exists, and make the related adjustments in the project files.

## Usage

```bash
mk-detemp <name> <project-name>
```

Replace `<name>` with the name of the person to be credited in the project files, and `<project-name>` with the name of the project for the README cleanup.

## Examples

```bash
mk-detemp "John Doe" "my-project"
mk-detemp "Jane Smith" "another-project"
```

## Notes

- The skill detects and removes common template files in the project.
- The skill requires both the name of the person to be credited and the project name. Omitting either is an error.
