{ self, inputs }:
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.programs.agentnix;
  json = pkgs.formats.json { };
  entry = lib.types.attrsOf json.type;
  reference =
    value:
    builtins.isAttrs value
    && (
      (builtins.attrNames value == [ "env" ] && builtins.isString value.env)
      || (
        builtins.attrNames value == [ "file" ]
        && builtins.isString value.file
        && !builtins.hasContext value.file
      )
    );
  safeSettings =
    value:
    if builtins.isAttrs value then
      lib.all (
        key:
        let
          normalized = lib.toLower (builtins.replaceStrings [ "_" "-" ] [ "" "" ] key);
          sensitive =
            lib.any (suffix: lib.hasSuffix suffix normalized) [
              "apikey"
              "apitoken"
              "accesstoken"
              "password"
              "secret"
            ]
            || normalized == "authorization";
          item = value.${key};
        in
        (
          (
            !sensitive
            || !builtins.isString item
            || item == ""
            || lib.hasPrefix "{env:" item
            || lib.hasPrefix "\${" item
          )
          && safeSettings item
        )
      ) (builtins.attrNames value)
    else if builtins.isList value then
      lib.all safeSettings value
    else
      true;
  validConfig =
    value:
    lib.all (provider: !(provider ? credential) || reference provider.credential) (
      builtins.attrValues (value.providers or { })
    )
    && lib.all (
      agent:
      lib.all reference (builtins.attrValues (agent.environment or { }))
      && safeSettings (agent.settings or { })
    ) (builtins.attrValues (value.agents or { }))
    && lib.all (
      server:
      lib.all reference (builtins.attrValues (server.environment or { }))
      && (!(server ? auth) || reference (server.auth.bearerToken or null))
    ) (builtins.attrValues (value.mcp or { }));
  validReferences = validConfig cfg && lib.all validConfig (builtins.attrValues cfg.profiles);
  manifest =
    assert lib.assertMsg validReferences
      "agentnix credentials must be env/file string references, never literal values or Nix paths";
    json.generate "agentnix-config.json" (
      {
        schemaVersion = 1;
        schedulerManagedExternally = true;
        inherit (cfg)
          mode
          agents
          providers
          mcp
          skills
          prompts
          profiles
          updates
          ;
        plugins = cfg.plugins;
        runtimePackages = lib.mapAttrs (_: pkg: toString pkg) agentPackages;
        runtimeVersions = lib.mapAttrs (_: pkg: pkg.version) agentPackages;
      }
      // lib.optionalAttrs (cfg.lockFile != null) { lockFile = cfg.lockFile; }
      // lib.optionalAttrs (cfg.lockSource != null) { runtimeLockFile = toString cfg.lockSource; }
    );
  # Keep the agent ID used by existing manifests and package locks.
  agents =
    if cfg.agents ? zcode-cli then
      (removeAttrs cfg.agents [ "zcode-cli" ]) // { zcode = cfg.agents.zcode-cli; }
    else
      cfg.agents;
  enabled = lib.filterAttrs (_: value: value.enable or true) agents;
  locked =
    if cfg.lockSource != null then
      self.lib.packagesFromLock {
        lockFile = cfg.lockSource;
        system = pkgs.stdenv.hostPlatform.system;
      }
    else
      { };
  packages = self.packages.${pkgs.stdenv.hostPlatform.system};
  agentPackages = lib.mapAttrs (
    name: _: locked.${name} or packages.${if name == "zcode" then "zcode-cli" else name}
  ) enabled;
  # Legacy CLI outputs expose zcode; the managed zcode-cli launcher uses them directly.
  applications = lib.attrValues (
    lib.filterAttrs (name: pkg: name != "zcode" || pkg.meta.mainProgram == "zcode-cli") agentPackages
  );
  cliArgs = [
    "${pkgs.coreutils}/bin/env"
    "XDG_CONFIG_HOME=${config.xdg.configHome}"
    "${cfg.package}/bin/agentnix"
    "--config"
    "${config.xdg.configHome}/agentnix/config.json"
    "--state-dir"
    "${config.xdg.stateHome}/agentnix"
  ];
  cli = lib.escapeShellArgs cliArgs;
  unitQuote =
    value:
    "\"" + builtins.replaceStrings [ "\\" "\"" "%" "$" ] [ "\\\\" "\\\"" "%%" "$$" ] value + "\"";
in
{
  options.programs.agentnix = {
    enable = lib.mkEnableOption "AI application environment management";
    package = lib.mkOption {
      type = lib.types.package;
      default = self.packages.${pkgs.stdenv.hostPlatform.system}.agentnix;
      description = "The agentnix CLI package.";
    };
    mode = lib.mkOption {
      type = lib.types.enum [
        "declarative"
        "managed"
      ];
      default = "declarative";
      description = "Who owns application package activation.";
    };
    lockFile = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      description = "Absolute path to the consumer-owned version lockfile.";
    };
    lockSource = lib.mkOption {
      type = lib.types.nullOr lib.types.path;
      default = null;
      description = "Lockfile included in the consumer flake source, with adjacent recipe artifacts. Separate from the writable runtime lockFile.";
    };
    agents = lib.mkOption {
      type = entry;
      default = { };
      description = "Application definitions keyed by identifier.";
    };
    zcode.enable = lib.mkEnableOption "the ZCode graphical application";
    providers = lib.mkOption {
      type = entry;
      default = { };
      description = "Provider definitions containing credential references only.";
    };
    mcp = lib.mkOption {
      type = entry;
      default = { };
      description = "MCP server definitions.";
    };
    skills = lib.mkOption {
      type = entry;
      default = { };
      description = "Selected skills and their sources.";
    };
    prompts = lib.mkOption {
      type = entry;
      default = { };
      description = "Selected prompt templates.";
    };
    profiles = lib.mkOption {
      type = entry;
      default = { };
      description = "Named configuration overrides.";
    };
    plugins = lib.mkOption {
      type = entry;
      default = { };
      description = "Plugin definitions, including plugins.superpowers.enable and agents.";
    };
    updates = lib.mkOption {
      type = json.type;
      default = {
        enable = false;
        activate = false;
        schedule = "daily";
      };
      description = "Optional user-level scheduled updates.";
    };
  };
  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = lib.all (
          name:
          builtins.elem name [
            "codex"
            "claude-code"
            "pi"
            "omp"
            "zcode"
            "mimo"
            "deepseek-harness"
            "opencode"
            "gemini"
            "qwen"
            "kimi"
          ]
        ) (builtins.attrNames enabled);
        message = "Unknown agentnix application identifier.";
      }
      {
        assertion = !(cfg.updates.activate or false) || cfg.mode == "managed";
        message = "Automatic agentnix activation requires managed mode.";
      }
      {
        assertion = !(cfg.agents ? zcode && cfg.agents ? zcode-cli);
        message = "Use agents.zcode-cli for the terminal agent; remove the legacy agents.zcode entry.";
      }
    ];
    home.packages = [
      cfg.package
    ]
    ++ lib.optionals (cfg.mode == "declarative") applications
    ++ lib.optional cfg.zcode.enable packages.zcode;
    xdg.mimeApps.defaultApplications."x-scheme-handler/zcode" = lib.mkIf cfg.zcode.enable (
      lib.mkDefault [ "zcode.desktop" ]
    );
    xdg.configFile."agentnix/config.json".source = manifest;
    home.sessionPath = lib.singleton "${config.xdg.stateHome}/agentnix/current/bin";
    home.activation.agentnix = lib.hm.dag.entryAfter [ "linkGeneration" ] ''
      run ${cli} apply ${lib.optionalString (cfg.mode == "declarative") "--configuration-only"}
    '';
    systemd.user.services.agentnix-update = lib.mkIf (cfg.updates.enable or false) {
      Unit.Description = "Update selected AI applications";
      Service = {
        Type = "oneshot";
        ExecStart = lib.concatMapStringsSep " " unitQuote (
          cliArgs
          ++ [
            "update"
            "--all"
          ]
          ++ lib.optionals ((cfg.updates.plugins or [ ]) != [ ]) ([ "--plugins" ] ++ cfg.updates.plugins)
          ++ lib.optional (!(cfg.updates.activate or false)) "--no-activate"
        );
      };
    };
    systemd.user.timers.agentnix-update = lib.mkIf (cfg.updates.enable or false) {
      Unit.Description = "Schedule AI application updates";
      Timer = {
        OnCalendar = cfg.updates.schedule or "daily";
        Persistent = true;
        RandomizedDelaySec = "15m";
      };
      Install.WantedBy = [ "timers.target" ];
    };
  };
}
