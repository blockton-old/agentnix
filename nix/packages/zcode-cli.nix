{
  lib,
  stdenv,
  nodejs,
  pnpm_10,
  pnpmConfigHook,
  fetchPnpmDeps,
  makeWrapper,
  python3,
  source,
}:
let
  metadata = builtins.fromJSON (builtins.readFile ./zcode-cli.json);
in
stdenv.mkDerivation (final: {
  pname = "zcode-cli";
  version = metadata.version;
  src = source;
  pnpmDeps = fetchPnpmDeps {
    inherit (final) pname version src;
    pnpm = pnpm_10;
    fetcherVersion = 3;
    hash = metadata.pnpmHash;
  };
  nativeBuildInputs = [
    nodejs
    pnpm_10
    pnpmConfigHook
    makeWrapper
    python3
  ];
  pnpmInstallFlags = [ "--config.node-linker=isolated" ];
  buildPhase = ''
    runHook preBuild
    pnpm --filter '@zcode/cli...' build
    runHook postBuild
  '';
  installPhase = ''
    runHook preInstall
    mkdir -p $out/lib/zcode $out/bin
    python ${./copy-node-closure.py} apps/zcode-cli/packages/cli $out/lib/zcode ${
      if stdenv.hostPlatform.isAarch64 then "arm64" else "x64"
    }
    makeWrapper ${nodejs}/bin/node $out/bin/zcode-cli --add-flags "$out/lib/zcode/entry/dist/zcode.cjs"
    runHook postInstall
  '';
  doInstallCheck = true;
  installCheckPhase = ''
    export HOME="$TMPDIR/test-home"
    mkdir -p "$HOME"
    $out/bin/zcode-cli --help > /dev/null
    $out/bin/zcode-cli doctor --json > /dev/null
  '';
  meta = {
    description = "ZCode terminal agent";
    mainProgram = "zcode-cli";
    license = lib.licenses.asl20;
    platforms = [
      "x86_64-linux"
      "aarch64-linux"
    ];
  };
})
