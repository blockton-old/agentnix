# opencode

Official project: https://github.com/anomalyco/opencode

- Flake package: `opencode`; upstream recipe attribute: `opencode`.
- Executable: `opencode`.
- Global native configuration: `~/.config/opencode/opencode.json`.
- Project native configuration: `opencode.json`.
- Native format: json.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
