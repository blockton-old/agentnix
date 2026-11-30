# Configuration

Global configuration defaults to `$XDG_CONFIG_HOME/agentnix/config.json` (normally `~/.config/agentnix/config.json`). Project overrides live at `.agentnix/config.json` and are applied only when `--project /absolute/project` is explicit. The CLI never automatically trusts a repository's configuration.

Precedence is global configuration, a selected `--profile`, then project configuration. Named objects merge by identifier; arrays are replaced, never implicitly appended. A profile must exist. Schema version 1 is documented in [`schemas/config.schema.json`](../schemas/config.schema.json); unknown fields are rejected.

```json
{
  "schemaVersion": 1,
  "mode": "managed",
  "agents": { "pi": { "enable": true }, "opencode": { "enable": true } },
  "profiles": {
    "development": {
      "plugins": { "superpowers": { "enable": true, "agents": ["pi", "opencode"] } }
    }
  }
}
```

```sh
agentnix --profile development apply --dry-run
agentnix --profile development apply
agentnix --profile development --project /path/to/project config diff
```

Global options (`--config`, `--state-dir`, `--profile`, `--project`) precede the subcommand. Inspection commands have `--json`; mutating commands have `--dry-run`. Dry runs perform no source downloads, package evaluation, credential reads, or writes. They report intended application/content selections and known field changes; unresolved sources and native validation are deferred until apply.

## Native settings and credentials

Each application entry accepts `enable`, `version`, `channel`, `provider`, `model`, `contextWindow`, `environment`, and `settings`. `settings` is a native-format escape hatch. Managed fields are validated for syntax and, where available, with the host's non-model diagnostics in a private candidate HOME. An arbitrary native setting is not guaranteed to be supported by every upstream release.

Use credential references only:

```json
{
  "agents": {
    "claude-code": {
      "enable": true,
      "environment": { "ANTHROPIC_API_KEY": { "file": "/run/user/1000/secrets/anthropic" } }
    }
  }
}
```

Environment references use `{"env":"VARIABLE_NAME"}`. File references use `{"file":"/runtime/path"}`. The generated launcher resolves values immediately before executing the application. Run the managed launchers through `.../agentnix/current/bin`; invoking a raw package output bypasses credential injection. Login sessions and application-owned authentication files remain writable in native locations.

Never put credentials in `settings`, URLs, command arguments, or Nix strings. Known credential fields are rejected. Home Manager requires secret file references to be **strings**, not Nix path literals: a path literal can cause Nix to copy a file into its store. Use a runtime secret service such as your existing sops-nix/agenix setup if desired; this repository does not configure one for you.

`runtimePackages`, `runtimeVersions`, and `schedulerManagedExternally` are reserved manifest fields emitted by Home Manager, not normal user options.

## Claude and Codex permissions

Enabling Claude Code or Codex adds user-level permission defaults. Set `agents.<id>.permissions` to customize them. Claude Code allows `git status` and `git diff`, asks for matching `git push` commands, and denies the listed force-push command patterns. The rules use [Claude's native pattern syntax](https://code.claude.com/docs/en/permissions#permission-rule-syntax). Codex defaults to `workspace-write`, `on-request`, and `auto_review`.

```json
{
  "agents": {
    "claude-code": {
      "enable": true,
      "permissions": { "allow": ["Bash(git status *)"] }
    },
    "codex": {
      "enable": true,
      "permissions": {
        "sandboxMode": "workspace-write",
        "approvalPolicy": "on-request",
        "approvalsReviewer": "user"
      }
    }
  }
}
```

Each Claude rule list replaces its corresponding default list. Set an empty list to clear that category. Defaults fill missing controls and preserve existing native values. Explicit options can replace those values. Assigning different values to the same field through `permissions` and `settings` is a configuration error. Set `permissions.enable = false` to opt out of the generated controls. Project configuration can set explicit options, and the default lists are generated at user scope.

Review the effective managed permission options and affected native fields with `config diff` before applying. The normal adoption procedure applies if agentnix is taking ownership of an existing native file. Disabling the generated controls restores previously owned values through the usual field ownership mechanism. Home Manager accepts the same `permissions` entries under `programs.agentnix.agents`.

## Ownership and conflicts

The first use of an existing native configuration requires `apply --adopt`. A private transaction backup retains the original whole file, including any native authentication fields it already contained. Treat the state directory as private; backups are never exported or written into Nix build sources.

The ownership manifest tracks individual JSON/TOML/YAML fields and symlinks. Unrelated fields survive merges. TOML comments are retained. JSON/YAML formatting may be normalized. Arrays are managed as whole values, so an external edit to a plugin list is a conflict rather than an implicit merge.

If an owned field or link changes externally, apply reports a conflict. Restore the expected field or deliberately remove/migrate ownership after backing up your files. `--adopt` is not a force-overwrite switch for subsequent edits. Foreign configuration symlinks are rejected. Disabling an integration restores previous field values and removes only owned resources.

The default state directory is `$XDG_STATE_HOME/agentnix`, normally `~/.local/state/agentnix`. Projects use `.agentnix/state` and a separate lock. A project can declare its own `lockFile` in `.agentnix/config.json`. Relative paths resolve beside the user manifest or against the explicit project root. Locks are platform-specific. Keep a separate lock for each architecture.


`config diff` checks basic setting changes and all existing ownership conflicts without network access or writes. With enabled integrations, `configurationComplete` is false: their selected targets are reported, but their exact file-level diff depends on resolving source artifacts during apply. `requiresAdoption` lists existing basic configuration files that need explicit adoption. Integration-only files may also require adoption when resolved.

Runtime credential references are replaced atomically when a profile switches between an environment variable and a file. Switching a content source's type replaces its old source fields. Generated fields or links with conflicting destinations are rejected instead of silently choosing one integration.
