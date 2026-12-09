# 3. Plan every output path before the first file is processed

- Status: accepted
- Date: 2026-12-09

## Context

Renaming with a pattern such as `{parent}_{n:03}` and writing in parallel can make two jobs pick the same name, or
overwrite a file that was already in the output folder. Detecting that at write time from several threads needs
locks and produces names that depend on timing.

## Decision

`plan()` renders every name up front, sanitises it for Windows (reserved names, forbidden characters, length) and
reserves it with `NameReserver`, case-insensitively, against both the batch and the disk. Workers only ever write to
the path they were given.

## Consequences

- Output names are deterministic: the same input list gives the same names, whatever the thread count.
- Existing files are never overwritten; a clash becomes `name-2.ext`.
- `--dry-run` and the GUI's rename preview show exactly what will be written.
