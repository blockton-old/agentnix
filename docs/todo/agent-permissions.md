# Agent permissions and approvals

**Goal**

Expose explicit permission and approval options for Claude Code and Codex in the agentnix manifest, using each client's native controls.

Added 2026-11-30.

**Status (2026-11-30)**

User-level defaults and explicit Claude Code and Codex permission options are implemented. Hooks remain open for discussion.

## What's already in the repo

- [Native settings](../configuration.md#native-settings-and-credentials) accept agent-specific fields through `settings` and run available native diagnostics.
- [`config diff` and field ownership](../configuration.md#ownership-and-conflicts) provide a way to preview changes and detect edits to managed fields.
- [Managed permissions](../configuration.md#claude-and-codex-permissions) provide editable defaults, native-field conflict checks, and a preview of the generated options.

## Follow-up for discussion

- Decide whether to support optional lifecycle hooks.
