# zcode

Official project: https://github.com/zai-org/ZCode

- Use `zcode-cli` in manifests and commands such as `agentnix init` and `agentnix update`. Existing manifests and locks using the agent ID `zcode` remain compatible.
- Flake package and executable: `zcode-cli`.
- Global native configuration: `~/.zcode/cli/config.json`.
- Project native configuration: `.zcode/config.json`.
- Native format: json.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
