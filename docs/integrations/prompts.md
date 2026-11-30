# Prompts

The original catalog provides `plan`, `review`, `debug`, `test`, and `document` Markdown templates. Select local, catalog, or exact-commit Git sources using the same source model as skills.

```json
{"prompts":{"review":{"agents":["pi","claude-code"],"source":{"type":"catalog","name":"review"}}}}
```

Prompt directories are application-specific: Codex uses `.codex/prompts`, Claude uses `.claude/commands`, Pi uses `.pi/agent/prompts`, and omp uses `.omp/agent/prompts` globally. Project mappings use the host's project directory. These are templates, not automatically appended system instructions.

Hosts without an implemented prompt mapping reject the selection. Their native extension/plugin mechanisms may offer other prompt formats; agentnix does not silently convert Markdown into a different command language. File contents are snapshotted, exported, and restored with the environment.
