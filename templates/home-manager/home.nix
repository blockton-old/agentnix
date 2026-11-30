{
  home.username = "user";
  home.homeDirectory = "/home/user";
  home.stateVersion = "25.11";
  programs.agentnix = {
    enable = true;
    agents.pi.enable = true;
  };
}
