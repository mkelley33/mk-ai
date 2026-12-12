---
name: mk-detemp
description: Update the name of the person to be credited in the project files using the first argument. Clean up the README file, giving it the second argument as the project name.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-detemp
---

# mk-detemp

Updates the name of the person to be credited in the project files and cleans up the README file with the specified project name. Removes the init-template script if it exists and makes related adjustments in the project files.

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

- The skill will automatically detect and remove common template files in the project.
- It will also set the name of the person to be credited in the project files using the provided argument.
- The skill requires the name of the person to be credited; omitting it will result in an error.
- The skill also requires the project name for the README cleanup; omitting it will result in an error.
