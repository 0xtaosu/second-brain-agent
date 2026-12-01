---
name: sb-metadata
description: Enrich or update YAML frontmatter (tags, description, created/updated dates) for specified Markdown notes while preserving body content and existing schema conventions. Supports single notes or user-specified batches.
---

# Markdown Metadata Enricher

## Workflow

1. Read the target note(s) and existing YAML frontmatter. For batch requests, confirm the exact file scope first and process each note based on its own body content.
2. Reuse existing workspace tags where accurate (inspect related notes or grep YAML `tags` rather than scanning every file blindly or confusing body list items with tags).
3. Write a concise, informative one-sentence `description` summarizing the note's concrete topic and takeaway (match the note's language or user preference).
4. Keep tags accurate and minimal—never pad generic tags just to hit a fixed count. Preserve accurate existing tags.

## Schema Compatibility

- Respect existing date field names (`created`/`updated` vs. `CreateTime`/`UpdateTime`); never create duplicate date schemas.
- Preserve non-empty creation dates; if missing, prefer reliable source metadata or git/file history rather than stamping today's date as the original publish date.
- Update the modification date only when actual content/metadata changed; do not churn timestamps on unchanged files.
- When creating new frontmatter, default to `tags`, `description`, `created`, `updated` (`YYYY-MM-DD`).
- Keep all unrelated fields (author, source URL, custom properties) and the entire note body untouched.
- Validate YAML syntax after writing and briefly report updated files and key fields.
