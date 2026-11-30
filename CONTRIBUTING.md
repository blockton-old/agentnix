# Contributing

Use English for source, comments, documentation, issues, and tests. Keep application-specific configuration in its adapter and shared behavior in the relevant internal module.

Start with `nix develop`, then run `pytest`, `ruff check src tests`, `ruff format --check src tests`, and `nix flake check`. Run affected application startup checks before changing a compatibility claim. Live provider tests are opt-in and must not require paid credentials in ordinary CI.

Follow [the adapter guide](docs/development/adding-an-agent.md). Never add user credentials, session data, generated personal configuration, or unpinned third-party code. Preserve upstream licenses and record source revisions. Submit a focused change with evidence of its behavior and known platform limitations.
