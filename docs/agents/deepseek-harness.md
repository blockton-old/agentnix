# deepseek-harness

Official project: https://github.com/deepseek-ai/deepseek-harness

- Flake package: `deepseek-harness`; upstream recipe attribute: `dsh`.
- Executable: `dsh`.
- Global native configuration: `~/.dsh/profiles/web/cordis.patch.yml`.
- Project native configuration: `Unsupported`.
- Native format: yaml.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
