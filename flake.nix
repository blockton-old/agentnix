{
  description = "Reproducible AI application environments, configuration, and integrations";
  inputs = {
    llm-agents.url = "github:numtide/llm-agents.nix";
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
    mcp-servers.url = "github:natsukium/mcp-servers-nix";
    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    superpowers = {
      url = "github:obra/superpowers";
      flake = false;
    };
    zcode = {
      url = "github:zai-org/ZCode";
      flake = false;
    };
  };
  outputs =
    inputs@{ self, nixpkgs, ... }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      eachSystem = nixpkgs.lib.genAttrs systems;
      forSystem = system: import nixpkgs { inherit system; };
      agents = {
        codex = "codex";
        claude-code = "claude-code";
        pi = "pi";
        omp = "omp";
        mimo = "mimo-code";
        deepseek-harness = "dsh";
        opencode = "opencode";
        gemini = "gemini-cli";
        qwen = "qwen-code";
        kimi = "kimi-code";
      };
    in
    {
      packages = eachSystem (
        system:
        let
          pkgs = forSystem system;
        in
        (nixpkgs.lib.mapAttrs (_: name: inputs.llm-agents.packages.${system}.${name}) agents)
        // {
          agentnix = pkgs.callPackage ./nix/packages/agentnix.nix {
            inherit inputs;
            source = self;
          };
          default = self.packages.${system}.agentnix;
          zcode-cli = pkgs.callPackage ./nix/packages/zcode-cli.nix { source = inputs.zcode; };
          zcode = import ./nix/packages/zcode-desktop.nix {
            package = inputs.llm-agents.packages.${system}.zcode;
          };
        }
      );
      apps = eachSystem (system: {
        default = {
          type = "app";
          program = "${self.packages.${system}.agentnix}/bin/agentnix";
        };
        agentnix = self.apps.${system}.default;
        zcode = {
          type = "app";
          program = nixpkgs.lib.getExe self.packages.${system}.zcode;
          meta.description = "Launch ZCode";
        };
      });
      lib = import ./nix/lib { inherit inputs; };
      homeManagerModules.default = import ./nix/modules/home-manager { inherit self inputs; };
      templates = {
        default = self.templates.home-manager;
        minimal = {
          path = ./templates/minimal;
          description = "Minimal agentnix consumer";
        };
        home-manager = {
          path = ./templates/home-manager;
          description = "Home Manager integration";
        };
      };
      devShells = eachSystem (
        system:
        let
          pkgs = forSystem system;
        in
        {
          default = pkgs.mkShell {
            packages = [
              (pkgs.python3.withPackages (p: [
                p.pytest
                p.jsonschema
                p.tomlkit
                p.pyyaml
                p.mcp
                p.build
                p.hatchling
              ]))
              pkgs.ruff
              pkgs.nixfmt
              pkgs.nix-update
              pkgs.git
            ];
            shellHook = ''export PYTHONPATH="$PWD/src''${PYTHONPATH:+:$PYTHONPATH}"'';
          };
        }
      );
      formatter = eachSystem (system: (forSystem system).nixfmt);
      checks = eachSystem (
        system:
        import ./nix/checks {
          inherit self inputs system;
          pkgs = forSystem system;
        }
      );
    };
}
