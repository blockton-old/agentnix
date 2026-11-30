{
  self,
  inputs,
  pkgs,
  system,
}:
let
  home = inputs.home-manager.lib.homeManagerConfiguration {
    inherit pkgs;
    modules = [
      self.homeManagerModules.default
      {
        home.username = "test";
        home.homeDirectory = "/home/test";
        home.stateVersion = "25.11";
        programs.agentnix.enable = true;
      }
    ];
  };
  nixos = inputs.nixpkgs.lib.nixosSystem {
    inherit system;
    modules = [
      inputs.home-manager.nixosModules.home-manager
      {
        system.stateVersion = "25.11";
        boot.loader.grub.enable = false;
        fileSystems."/" = {
          device = "/dev/test";
          fsType = "ext4";
        };
        users.users.test = {
          isNormalUser = true;
          home = "/home/test";
        };
        home-manager.users.test = {
          imports = [ self.homeManagerModules.default ];
          home.stateVersion = "25.11";
          programs.agentnix = {
            enable = true;
            agents.zcode-cli.enable = true;
            zcode.enable = true;
          };
        };
      }
    ];
  };
in
{
  catalog = import ./catalog.nix {
    inherit
      self
      inputs
      pkgs
      system
      ;
  };
  cli = self.packages.${system}.agentnix;
  home-manager = home.activationPackage;
  home-manager-nixos-eval = pkgs.runCommand "agentnix-nixos-module-eval" { } ''
    # Interpolating drvPath evaluates the complete NixOS/Home Manager module graph.
    echo '${builtins.unsafeDiscardStringContext nixos.config.system.build.toplevel.drvPath}' > $out
  '';
  schemas =
    pkgs.runCommand "agentnix-schema-check"
      { nativeBuildInputs = [ (pkgs.python3.withPackages (p: [ p.jsonschema ])) ]; }
      ''
        python - <<'PYTHON'
        import json, pathlib, jsonschema
        for path in pathlib.Path('${self}/schemas').glob('*.json'):
            jsonschema.Draft202012Validator.check_schema(json.loads(path.read_text()))
        PYTHON
        touch $out
      '';
}
