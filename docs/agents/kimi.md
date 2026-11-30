# kimi

Official project: https://github.com/MoonshotAI/kimi-code

- Flake package: `kimi`; upstream recipe attribute: `kimi-code`.
- Executable: `kimi`.
- Global native configuration: `~/.kimi-code/config.toml`.
- Project native configuration: `.kimi-code/local.toml`.
- Native format: toml.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
