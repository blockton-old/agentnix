# omp

Official project: https://github.com/can1357/oh-my-pi

- Flake package: `omp`; upstream recipe attribute: `omp`.
- Executable: `omp`.
- Global native configuration: `~/.omp/agent/config.yml`.
- Project native configuration: `.omp/config.yml`.
- Native format: yaml.
- Package startup: passed locally on x86_64 Linux; native ARM execution remains a CI check.

See the [capability matrix](README.md), [provider guide](../providers.md), and [verification record](../development/verification.md) for feature-specific evidence. Native settings are an escape hatch, not a guarantee that every upstream option is understood. Application-owned authentication and session files are not managed or exported.
