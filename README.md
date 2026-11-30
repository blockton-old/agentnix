# agentnix

An independent Nix flake and Python CLI for reproducible AI application environments on Linux. Select applications, providers, MCP servers, skills, prompts, and pinned plugins from one configuration.

The project exports packages for `x86_64-linux` and `aarch64-linux`, a Home Manager module, starter templates, and the `agentnix` command. It does not depend on a personal NixOS configuration. Original code and catalog content are MIT licensed; packaged applications and upstream plugins retain their own licenses.

**Release status:** initial release candidate. All eleven application packages passed startup checks locally on x86_64 Linux. Both architecture outputs evaluate. Native ARM builds run in the supplied GitHub workflow and have not been executed in this workspace. Read the [capability matrix](docs/agents/README.md) and [verification record](docs/development/verification.md) before interpreting installation as full integration.

## Quick start

Enable Nix flakes, then install the management CLI from GitHub.

```sh
nix profile install github:blockton/agentnix#agentnix
agentnix init --preset development --agents pi opencode
agentnix config diff
agentnix apply --dry-run
agentnix apply
```

Add `${XDG_STATE_HOME:-$HOME/.local/state}/agentnix/current/bin` to your shell's `PATH`. Home Manager does this automatically. Use each application's normal login flow, or configure a provider with a runtime credential reference. `apply` does not log you into a model provider.

The development preset enables pinned Superpowers for selected compatible hosts. `agentnix init` without a preset enables nothing. Existing native configuration files require `agentnix apply --adopt`; adoption backs up their original contents and preserves unrelated fields.

All eleven managed agents are optional: `codex`, `claude-code`, `pi`, `omp`, `zcode-cli`, `mimo`, `deepseek-harness`, `opencode`, `gemini`, `qwen`, and `kimi`. DeepSeek Harness is experimental.

ZCode is available as a graphical application on Linux x86-64 and ARM64. Run `nix run github:blockton/agentnix#zcode` for the graphical app and `nix run github:blockton/agentnix#zcode-cli` for the terminal agent. See [using both editions](docs/home-manager.md#zcode).

## Home Manager

Add the GitHub flake to your configuration.

```nix
# Consumer flake input
inputs.agentnix.url = "github:blockton/agentnix";
```

Add `inputs.agentnix.homeManagerModules.default` to the `modules` list of your standalone Home Manager configuration or to `home-manager.users.<name>.imports` in a NixOS flake. Then set the options in your Home Manager module.

```nix
{
  programs.agentnix = {
    enable = true;
    mode = "declarative";
    agents = {
      codex.enable = true;
      claude-code.enable = true;
      pi.enable = true;
      opencode.enable = true;
    };
    plugins.superpowers = {
      enable = true;
      agents = [ "codex" "claude-code" "pi" "opencode" ];
    };
  };
}
```

The starter templates are available with `nix flake init -t github:blockton/agentnix#minimal` and `nix flake init -t github:blockton/agentnix#home-manager`. Build and activate using your normal Home Manager or NixOS workflow. On an existing installation, review and explicitly adopt native configuration before activation; the activation script never assumes adoption. See [Home Manager integration](docs/home-manager.md) for the first adoption procedure and consumer-owned version locks.

## Two installation modes

| Mode | Package activation | Configuration source |
| --- | --- | --- |
| Declarative | Home Manager / NixOS rebuild | Nix generates a versioned JSON manifest |
| Managed | `agentnix` activates a dedicated environment | JSON, or a Home Manager-generated manifest |

Applications in a state directory cannot switch ownership between modes silently. The CLI never edits Nix source files. Updates resolve official upstream versions and regenerate hashes and dependency metadata in consumer-owned recipe snapshots, independently of this repository's revision.

```sh
agentnix list --json
agentnix status --json
agentnix update pi --dry-run
agentnix update pi
agentnix update --all
agentnix update --plugins superpowers
agentnix pin pi 1.7.0
agentnix rollback --dry-run
agentnix rollback
agentnix doctor
agentnix doctor --probe-mcp
agentnix export ./my-ai-environment
```

Application updates and plugin updates are separate. Stable releases and manual updates are the defaults. ZCode CLI source updates require an exact commit or `channel = "preview"`; DeepSeek Harness preview releases also require explicit selection. A failed selected component prevents the entire update set from activating.

Optional systemd user timers support schedules and checked managed activation. Declarative timers prepare lock state for the next rebuild. See [updates and recovery](docs/updates.md).

## Configuration and content

- [Configuration reference](docs/configuration.md): profiles, project overrides, ownership, credentials.
- [Providers](docs/providers.md): protocol compatibility and runtime key injection.
- [MCP catalog](docs/integrations/mcp.md): GitHub, Context7, Playwright, Fetch, Git, Filesystem.
- [Skills](docs/integrations/skills.md) and [prompts](docs/integrations/prompts.md): original catalog content, local directories, exact Git revisions.
- [Superpowers](docs/integrations/superpowers.md): native host registration, partial integrations, approvals, rollback.
- [Architecture](docs/development/architecture.md), [adapter guide](docs/development/adding-an-agent.md), and [contribution guide](CONTRIBUTING.md).

The flake reuses pinned recipes from [llm-agents.nix](https://github.com/numtide/llm-agents.nix) and [mcp-servers-nix](https://github.com/natsukium/mcp-servers-nix). Superpowers comes from [obra/superpowers](https://github.com/obra/superpowers). No upstream installer is allowed to choose an unpinned plugin revision.

For faster package installation, you may explicitly configure the upstream [Numtide binary cache](https://github.com/numtide/llm-agents.nix#binary-cache). Cache trust is a consumer choice; this project does not modify system-wide Nix settings.

## Development

```sh
nix develop
pytest
ruff check src tests
ruff format --check src tests
nix flake check --no-build --all-systems
nix build .#agentnix .#checks.x86_64-linux.home-manager
```

Ordinary tests make no paid API calls. The package workflow builds and starts each application on native x86_64 and ARM runners. Interactive trust approvals, live provider requests, and application session-data migrations are separate concerns. A TUI, management website, and model-weight management are outside this release.
