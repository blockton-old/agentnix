# Architecture

One Python application owns orchestration. `cli/` handles arguments and output; `service.py` composes configuration, package preparation, content, ownership, and transactions. Application metadata lives under `agents/<id>/`; format-specific provider/MCP/plugin rendering is shared by the corresponding focused integration module.

`config/` validates schema versions, merges named entries, and serializes JSON/TOML/YAML. `sources/` resolves local, catalog, and exact Git artifacts. `updates/` resolves releases and delegates hash/metadata generation to pinned upstream recipes. `state/` holds locks, field ownership, write-ahead journals, and generation backups.

The Nix flake exports the Python package and optional host packages, one Home Manager module, templates, formatting, checks, and `lib.packagesFromLock`. Runtime credentials never enter derivation arguments. The module generates a manifest consumed by exactly the same Python service used in standalone managed mode.

```text
Nix options / JSON + profile + explicit project
                    |
             validated manifest
                    |
       resolve -> stage -> build -> check
                    |
        native configuration + owned links
                    |
      journal -> lock state + active generation
```

Recipe artifacts are content-addressed; full recipes include upstream dependency metadata instead of synthesizing only a version string. Managed launcher generations are derived from their command/credential-reference specifications. Mutable application sessions remain outside both artifacts and transaction restoration.

A transaction protects local activation, not remote services or arbitrary writes performed by an application after launch. Nix package sandboxing and host trust policies remain separate controls. Source APIs and package layouts can change; fail closed when the intended version cannot be built or a known integration file disappears.
