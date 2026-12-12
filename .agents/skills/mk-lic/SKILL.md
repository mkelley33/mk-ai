---
name: mk-lic
description: >-
  Generate or update license file(s) for a project. It takes two arguments.
  The first specifies the license type (e.g., MIT, Apache-2.0) and the second
  specifies the name of the person to be credited in the license. It detects
  the relevant target files, and applies it to the project and all relevant
  files.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-lic
---

# mk-lic

Generates or updates license file(s) for a project. Specify the license type (e.g., MIT, Apache-2.0) as the first argument,
and the name of the person to be credited in the license as the second argument, and it will apply the license to the project and all relevant files.

## Usage

```bash
mk-lic <license-type> <name>
```

Replace `<license-type>` with the desired license (e.g., MIT, Apache-2.0), and `<name>` with the name of the person to be credited in the license.

## Examples

```bash
mk-lic MIT "John Doe"
mk-lic Apache-2.0 "Jane Smith"
```

## Notes

- The skill will automatically detect the relevant files in the project and apply the specified license.
- If a license file already exists, it will be updated to match the specified license type.
- Supported license types include common open-source licenses such as MIT, Apache-2.0, GPL-3.0, and more.
- The skill requires both the license type and the name of the person to be credited; omitting either will result in an error.
