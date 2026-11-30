# Home Manager and NixOS

The public module is `homeManagerModules.default`. It works in standalone Home Manager and through the official Home Manager NixOS module. There is no separate agentnix NixOS system module. Enable Nix flakes in the host's existing setup.

Set `inputs.agentnix.url = "github:blockton/agentnix";` in your flake. For the integrated example below, pass your flake inputs to the NixOS module through `specialArgs`.

```nix
{ inputs, ... }:
{
  home-manager.users.alice = {
    imports = [ inputs.agentnix.homeManagerModules.default ];
    home.stateVersion = "25.11";
    programs.agentnix = {
      enable = true;
      agents.pi.enable = true;
    };
  };
}
```

The module installs the CLI, generates the same schema-v1 manifest used by the Python CLI, adds the launcher directory to `home.sessionPath`, and applies owned native configuration after Home Manager links the manifest. In declarative mode Home Manager owns the agent packages. In managed mode agentnix builds its dedicated agent environment.

## ZCode

Home Manager can install the graphical ZCode app in either mode. To enable both editions:

```nix
programs.agentnix = {
  enable = true;
  zcode.enable = true;
  agents.zcode-cli.enable = true;
};
```

Open **ZCode** from the application menu or run `zcode`. Run `zcode-cli` for the terminal agent. The graphical app follows the pinned flake packages. The CLI version follows the agent lock. Existing `agents.zcode` entries still refer to the terminal agent. Reapply existing user and project environments to regenerate the `zcode-cli` launcher.

## Adopting existing files

Build your Home Manager configuration first. Inspect the generated `agentnix/config.json` in its `home-files` output. Before activating, run the built CLI with `XDG_CONFIG_HOME` set to the configured value and pass `--state-dir` with the configured `xdg.stateHome` plus `/agentnix`. Use `--config /path/to/generated/agentnix/config.json apply --configuration-only --adopt` in declarative mode and `apply --adopt` in managed mode. If the manifest includes relative local sources, use absolute paths for them in the consumer configuration before building so adoption and activation resolve the same files. Then activate Home Manager normally. Migrate ownership of any existing symlinked native configuration before adopting it.

## Consumer-owned package locks

Two paths serve different purposes:

- `lockFile`: a writable absolute **string** path used by the running CLI.
- `lockSource`: a Nix **path** included in the consumer's flake source, read when evaluating packages. Its adjacent `agentnix-artifacts/` directory must also be included.

Initially omit `lockSource` and install the base pinned recipes. Set a writable `lockFile`, then run `agentnix update --all`. Declarative updates build and check candidates but do not activate applications. Add the resulting lock and artifact directory to the consumer repository, then configure:

```nix
programs.agentnix = {
  enable = true;
  mode = "declarative";
  lockFile = "${config.home.homeDirectory}/my-config/agentnix.lock.json";
  lockSource = ./agentnix.lock.json;
  agents.pi.enable = true;
};
```

Run the normal rebuild after inspecting the changes. The CLI never rewrites this Nix code. Each recorded recipe snapshot includes its own `flake.lock` and generated dependency files. `lib.packagesFromLock { lockFile = ./agentnix.lock.json; system = "x86_64-linux"; }` exposes the same packages without the module.

Do not point `lockFile` into `/nix/store`. Updating one architecture's lock on another architecture is rejected. A declared manifest and a prepared lock can temporarily differ until a rebuild; `status` reports active and prepared versions separately. Home Manager runtime bindings select the actual activated package and plugin configuration format.

## Scheduling

```nix
programs.agentnix.updates = {
  enable = true;
  schedule = "daily";
  activate = false; # Set true only with mode = "managed".
  plugins = [ "superpowers" ]; # Optional; otherwise application updates only.
};
```

Home Manager owns `agentnix-update.service` and `.timer`. A user session must provide the environment variables referenced by applications; secret files can be read at launch instead. Timers prepare declarative locks for your next rebuild. Project overrides and named profiles are CLI selections; the Home Manager timer uses its global generated manifest.


Initial declarative activation snapshots the base recipes into the writable lock directory. If `lockSource` is supplied, the module also supplies its immutable location so a fresh account can import the matching recipe artifacts without losing reproducibility. The activation and timer commands explicitly use Home Manager's configured state directory and quote paths with spaces. An export of a declarative environment restores through managed mode; adopting that export into Home Manager requires the normal `lockSource` setup.
