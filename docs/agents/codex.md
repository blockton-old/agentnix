# codex

Official project: https://github.com/openai/codex

- Flake package: `codex`; upstream recipe attribute: `codex`.
- Executable: `codex`.
- Global native configuration: `~/.codex/config.toml`.
- Project native configuration: `.codex/config.toml`.
- Native format: toml.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
