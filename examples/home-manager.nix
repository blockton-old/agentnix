{ inputs, ... }:
{
  imports = [ inputs.agentnix.homeManagerModules.default ];
  programs.agentnix = {
    enable = true;
    mode = "declarative";
    agents = {
      pi.enable = true;
      opencode.enable = true;
    };
    plugins.superpowers = {
      enable = true;
      agents = [
        "pi"
        "opencode"
      ];
    };
    updates = {
      enable = false;
      schedule = "daily";
      activate = false;
    };
  };
}
