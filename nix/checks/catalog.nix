{
  self,
  inputs,
  pkgs,
  system,
}:
let
  entries = map (file: builtins.fromJSON (builtins.readFile (self + "/catalog/mcp/${file}"))) (
    builtins.attrNames (builtins.readDir (self + "/catalog/mcp"))
  );
  package =
    entry:
    if entry.name == "github" then
      pkgs.github-mcp-server
    else
      inputs.mcp-servers.packages.${system}.${entry.package};
  valid = builtins.all (entry: (package entry).meta.mainProgram == entry.command) entries;
  versions = map (entry: {
    name = entry.name;
    version = (package entry).version;
  }) entries;
in
assert pkgs.lib.assertMsg valid "MCP catalog executable does not match pinned package metadata";
pkgs.writeText "agentnix-mcp-catalog-check" (builtins.toJSON versions)
