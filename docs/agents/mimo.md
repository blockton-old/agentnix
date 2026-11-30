# mimo

Official project: https://github.com/XiaomiMiMo/MiMo-Code

- Flake package: `mimo`; upstream recipe attribute: `mimo-code`.
- Executable: `mimo`.
- Global native configuration: `~/.config/mimocode/mimocode.json`.
- Project native configuration: `.mimocode/mimocode.json`.
- Native format: json.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
