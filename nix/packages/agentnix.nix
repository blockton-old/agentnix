{
  lib,
  python3Packages,
  makeWrapper,
  nix,
  git,
  nix-update,
  cacert,
  source,
  inputs,
}:
python3Packages.buildPythonApplication {
  pname = "agentnix";
  version = "0.1.0";
  src = source;
  pyproject = true;
  build-system = [ python3Packages.hatchling ];
  dependencies = with python3Packages; [
    jsonschema
    tomlkit
    pyyaml
    mcp
    anyio
    httpx2
  ];
  nativeBuildInputs = [ makeWrapper ];
  nativeCheckInputs = [ python3Packages.pytestCheckHook ];
  pythonImportsCheck = [ "agentnix" ];
  postFixup = ''
    wrapProgram $out/bin/agentnix \
      --prefix PATH : ${
        lib.makeBinPath [
          nix
          git
          nix-update
        ]
      } \
      --set-default SSL_CERT_FILE ${cacert}/etc/ssl/certs/ca-bundle.crt \
      --set AGENTNIX_COMMAND "$out/bin/agentnix" \
      --set AGENTNIX_FLAKE ${source} \
      --set AGENTNIX_RECIPES ${inputs.llm-agents} \
      --set AGENTNIX_RECIPE_REV ${inputs.llm-agents.rev} \
      --set AGENTNIX_SUPERPOWERS ${inputs.superpowers} \
      --set AGENTNIX_SUPERPOWERS_REV ${inputs.superpowers.rev}
  '';
  meta = {
    description = "Manage reproducible AI environments";
    license = lib.licenses.mit;
    mainProgram = "agentnix";
    platforms = [
      "x86_64-linux"
      "aarch64-linux"
    ];
  };
}
