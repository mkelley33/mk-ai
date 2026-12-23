---
name: mk-sym
description: >
  Creates symbolic links for files and directories from a source path and a
  target path. The source is the existing file or directory you want to link
  from, and the target is the location of the new symlink.
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-sym
  args: source target
---

# mk-sym

Create a symbolic link from the source to the target path. You, the model, perform the operation in your own turn, with no API call, no key, and no network.
If a user specifies a source ending in a slash (`/`), treat it as a directory.
If a user specifies a source ending in a slash and asterisk (`/*`), treat it as all files within the directory.
Add the symlink to .gitignore so that git does not track it.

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
