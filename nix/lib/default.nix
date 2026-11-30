{ inputs }:
{
  packagesFromLock =
    { lockFile, system }:
    let
      lock = builtins.fromJSON (builtins.readFile lockFile);
      schema = builtins.fromJSON (builtins.readFile ../../schemas/lock.schema.json);
      root = builtins.dirOf (toString lockFile);
      artifactPaths =
        map (entry: entry.recipe.path) (builtins.attrValues lock.agents)
        ++ map (entry: entry.path) (builtins.attrValues lock.plugins ++ builtins.attrValues lock.sources);
      validArtifactPath =
        path: builtins.isString path && builtins.match schema."$defs".artifactPath.pattern path != null;
      package =
        _: entry:
        let
          source = builtins.path {
            path = root + "/" + entry.recipe.path;
            name = "agentnix-recipe";
            sha256 = entry.recipe.narHash;
          };
          flake = builtins.getFlake (
            "path:"
            + builtins.unsafeDiscardStringContext (toString source)
            + "?narHash="
            + builtins.replaceStrings [ "+" "/" "=" ] [ "%2B" "%2F" "%3D" ] entry.recipe.narHash
          );
        in
        flake.packages.${system}.${entry.recipe.attribute};
    in
    if (lock.schemaVersion or null) != schema.properties.schemaVersion.const then
      throw "Unsupported agentnix lock schema"
    else if lock.system != system then
      throw "agentnix lockfile platform does not match this system"
    else if !builtins.all validArtifactPath artifactPaths then
      throw "Invalid agentnix lock artifact path"
    else
      builtins.mapAttrs package lock.agents;
}
