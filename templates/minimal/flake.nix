{
  description = "A managed AI environment consumer";
  inputs.agentnix.url = "github:blockton/agentnix";
  outputs =
    { agentnix, ... }:
    let
      eachSystem =
        f:
        builtins.listToAttrs (
          map
            (system: {
              name = system;
              value = f system;
            })
            [
              "x86_64-linux"
              "aarch64-linux"
            ]
        );
    in
    {
      packages = eachSystem (system: {
        default = agentnix.packages.${system}.agentnix;
      });
      apps = eachSystem (system: {
        default = agentnix.apps.${system}.agentnix;
      });
    };
}
