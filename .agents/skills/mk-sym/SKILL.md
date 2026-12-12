---
name: mk-sym
description: >
  Symlink creation utility that lets you create symbolic links for files and
  directories easily by specifying the source and target paths. The source
  should be the existing file or directory you want to link from, and the target
  should be the desired symlink location.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-sym
  args: source target
---

# mk-sym

Create a symbolic link from the source to the target path. You (the model) perform the operation directly in your own turn — no API call, no key, no network.
If a user specifies a source ending in a slash (`/`), treat it as a directory.
If a user specifies a source ending in a slash and asterisk (`/*`), treat it as all files within the directory.
Add the symlink to .gitignore to prevent it from being tracked by git.

---

## Argument

| # | Name | Required | Example |
|---|------|----------|---------|
| 1 | `source` | yes | /path/to/existing/file |
| 2 | `target` | yes | /path/to/symlink/location |

If no source or target is supplied, ask for it before proceeding.

If the `target` already exists, unlink it before creating the new symlink, but
ask the user for confirmation before unlinking it.

## Usage

```bash
/mk-sym /path/to/existing/file /path/to/symlink/location
```
