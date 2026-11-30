# qwen

Official project: https://github.com/QwenLM/qwen-code

- Flake package: `qwen`; upstream recipe attribute: `qwen-code`.
- Executable: `qwen`.
- Global native configuration: `~/.qwen/settings.json`.
- Project native configuration: `.qwen/settings.json`.
- Native format: json.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
