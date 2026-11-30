{
  inputs = {
    agentnix.url = "github:blockton/agentnix";
    nixpkgs.follows = "agentnix/nixpkgs";
    home-manager.follows = "agentnix/home-manager";
  };
  outputs =
    {
      nixpkgs,
      agentnix,
      home-manager,
      ...
    }:
    {
      homeConfigurations.user = home-manager.lib.homeManagerConfiguration {
        pkgs = import nixpkgs { system = "x86_64-linux"; };
        modules = [
          agentnix.homeManagerModules.default
          ./home.nix
        ];
      };
    };
}
