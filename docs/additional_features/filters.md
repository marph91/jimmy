---
description: This page describes how you can filter data before converting with Jimmy.
---

There are some simple filters to select which data to convert. For more complex filtering, a separate plugin or script should be used.

## Available Filters

Title and tag filters support wildcards and are case-sensitive.

- Exclude or include specific notes (`--exclude-notes`, `--include-notes`)
- Exclude or include notes with specific tags (`--exclude-notes-with-tags`, `--include-notes-with-tags`)
- Exclude or include the tags themselves (`--exclude-tags`, `--include-tags`)
- Exclude notes created before a date (`--exclude-notes-older-than YYYY-MM-DD`)

The date filter keeps notes created on or after the specified calendar date and
notes without a creation date. It uses the creation date supplied by the source
format converter, which can come from export metadata or filesystem timestamps.
It does not use the note's modification date. Filters cannot be combined.

To check the exact command, visit the help page (`--help`).

## Limitations

Filtering by notebooks is not possible, because nesting can yield some ambiguities.

## Examples

```sh
# show the help
jimmy-linux --help

# convert specific notes only
jimmy-linux cli obsidian_vault/ --format obsidian --include-notes "Sample note" "Second sample note"

# exclude notes with a tag
jimmy-linux cli obsidian_vault/ --format obsidian --exclude-notes-with-tags "ignore this tag"

# keep notes dated 2026-06-02 or later, and undated notes
jimmy-linux cli keep-export.zip --format google_keep --exclude-notes-older-than 2026-06-02

# don't convert any tags
jimmy-linux cli obsidian_vault/ --format obsidian --exclude-tags "*"
```
