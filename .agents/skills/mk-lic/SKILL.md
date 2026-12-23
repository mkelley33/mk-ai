---
name: mk-lic
description: >-
  Generate or update the license files for a project. It takes two arguments.
  The first is the license type, such as MIT or Apache-2.0, and the second is
  the name of the person to be credited in the license. It detects the
  relevant target files, and applies the license to the project and all
  relevant files.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-lic
---

# mk-lic

Generate or update the license files for a project. The first argument is the license type, such as MIT or Apache-2.0.
The second argument is the name of the person to be credited in the license. Apply the license to the project and all relevant files.

## Usage

```bash
mk-lic <license-type> <name>
```

Replace `<license-type>` with the license type, such as MIT or Apache-2.0, and `<name>` with the name of the person to be credited in the license.

## Examples

```bash
mk-lic MIT "John Doe"
mk-lic Apache-2.0 "Jane Smith"
```

## Notes

- The skill detects the relevant files in the project and applies the license to them.
- If a license file already exists, the skill updates it to match the license type.
- The skill supports common open-source licenses, such as MIT, Apache-2.0, and GPL-3.0.
- The skill requires both the license type and the name of the person to be credited. Omitting either is an error.
