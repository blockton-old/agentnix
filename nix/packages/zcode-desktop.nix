{ package }:
package.overrideAttrs (previous: {
  # Desktop and browser launches must resolve the GUI even with an older CLI on PATH.
  postFixup = (previous.postFixup or "") + ''
    desktopFile="$out/share/applications/zcode.desktop"
    chmod u+w "$desktopFile"
    substituteInPlace "$desktopFile" \
      --replace-fail 'Exec=zcode %U' "Exec=$out/bin/zcode %U"
  '';
  postInstallCheck = (previous.postInstallCheck or "") + ''
    test -x "$out/bin/zcode"
    test ! -e "$out/bin/zcode-cli"
    grep -Fx "Exec=$out/bin/zcode %U" "$out/share/applications/zcode.desktop"
    grep -Ex 'MimeType=x-scheme-handler/zcode;?' "$out/share/applications/zcode.desktop"
  '';
})
