# Skills

The original MIT catalog contains `planning`, `code-review`, `debugging`, `testing`, `documentation`, and `nix-development`. Every skill has a `SKILL.md` with validated name/description frontmatter. Supporting files are retained when a directory is selected.

```json
{"skills":{"planning":{"agents":["codex","pi"],"source":{"type":"catalog","name":"planning"}}}}
```

A local source is `{"type":"local","path":"./my-skill"}`. Relative paths resolve beside the global manifest or against the explicit project root. A Git source is `{"type":"git","url":"https://github.com/owner/repository","rev":"<exact 40-character commit>","subdir":"skills/my-skill"}`. Branch names and tags are not accepted as Git revisions.

Content is snapshotted and hashed before activation. Changes to the original local directory require another apply. Subdirectory traversal and symlinks escaping a selected content directory are rejected. A conflicting skill name is never silently overwritten. Disabling a skill removes its owned link and leaves unrelated skills intact.

Read third-party instructions before selecting them. agentnix preserves resources and licenses but does not rewrite a skill's behavior or promise identical tool availability across hosts. Superpowers is managed separately as a plugin; choosing skills-only for it is an explicit partial integration.

Content snapshots accept relative symlinks that remain inside the selected directory. Absolute symlinks are rejected because they would keep pointing to the original checkout after export.
