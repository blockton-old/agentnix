# Home Manager starter

This flake uses [agentnix on GitHub](https://github.com/blockton/agentnix). Set `system` in `flake.nix` to your platform. Set your username and home directory in `home.nix`. Keep your existing Home Manager `home.stateVersion` when importing this module into an existing configuration.

Build `nix build .#homeConfigurations.user.activationPackage`, review it, then activate through your normal Home Manager workflow. Existing native application configuration requires explicit adoption; see the [Home Manager guide](https://github.com/blockton/agentnix/blob/main/docs/home-manager.md).
