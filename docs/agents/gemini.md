# gemini

Official project: https://github.com/google-gemini/gemini-cli

- Flake package: `gemini`; upstream recipe attribute: `gemini-cli`.
- Executable: `gemini`.
- Global native configuration: `~/.gemini/settings.json`.
- Project native configuration: `.gemini/settings.json`.
- Native format: json.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
