# Repository Guidelines

## Project Structure

- `src/agentnix/` contains the Python management CLI. `cli/` handles commands, `service.py` coordinates operations, and `agents/` contains per-application adapters and the registry.
- `flake.nix` exposes packages, checks, development shells, and templates. `nix/` contains package recipes, Home Manager modules, and flake checks. `ci/` holds native startup and upstream update checks.
- `catalog/` holds bundled MCP definitions, skills, prompts, plugins, and recipe metadata. `schemas/` defines JSON formats, while `examples/` and `templates/` show consumer configurations.
- `tests/unit/` covers individual components, `tests/integration/` exercises workflows, and `tests/fixtures/` holds test helpers.

## Build, Test, and Development

- `nix develop` enters the development shell. From that shell, `python -m agentnix --help` runs the CLI from source.
- `pytest` runs the offline Python suite. Use `pytest tests/integration/test_updates.py` to focus on update behavior.
- `ruff check src tests` runs linting. `ruff format --check src tests` checks Python formatting.
- `nix build .#agentnix` builds the packaged CLI and runs its Python checks. `nix flake check` also checks schemas, the MCP catalog, and Home Manager on the current system.
- `nix flake check --no-build --all-systems` evaluates both supported Linux architectures, `x86_64-linux` and `aarch64-linux`.

## Coding Style and Naming

Use English for code, comments, documentation, and tests. Use four spaces for Python, `snake_case` for functions and modules, and Ruff’s 100-column setting. Use two spaces for Nix and format changed Nix files with `nixfmt <file>`. Keep host-specific behavior in its adapter. Public agent IDs use kebab-case where needed, such as `claude-code`, while Python packages use underscores, such as `claude_code`.

## Testing Guidelines

Use pytest files named `test_*.py` and functions named `test_*`. Cover changed behavior with focused regression tests. CI has no numeric coverage threshold. Use temporary home and state directories for configuration or startup checks. Run affected native startup checks before changing compatibility claims. Keep live provider tests opt-in and out of ordinary CI.

## Commits and Pull Requests

Use an imperative subject in the history’s `type(scope): summary` style, such as `fix(runtime): isolate project state`. Keep PRs focused and fill out the Behavior, Validation, and Compatibility sections. Report checks and architectures exercised, disclose migration needs, and keep credentials and personal session data out of changes.
