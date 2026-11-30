# Updates, reproducibility, and recovery

`apply` initially installs the recipes pinned in this flake, unless an explicit application version is configured. `update NAME` and `update --all` resolve upstream releases directly. `update --plugins superpowers` affects the plugin independently. Neither requires updating this project's revision.

An application update copies the locked upstream recipe into staging, selects the exact version, runs its upstream updater (or `nix-update` for standard recipes), regenerates source/dependency hashes and lockfiles, verifies the resulting version, builds, and runs isolated startup checks. The modern upstream package-URL resolver is also constrained to the selected primary release. Unrelated dependency lookups retain their normal behavior.

omp's native build uses the exact nightly compiler declared by the selected release's `rust-toolchain.toml`. Its consumer-owned recipe includes a pinned, hash-verified Rust overlay and `agentnix-toolchain.json`, so exports preserve the compiler selection without changing this project's `flake.lock`. The pinned recipe also runs omp's worker and dashboard smoke test during installation. A changed toolchain format, unavailable nightly, or incompatible recipe layout stops the update.

An uncached omp release build can take tens of minutes, including Rust compilation and link-time optimization. Later installations and export restoration can reuse the same Nix store output. The active version remains available while the candidate builds.

ZCode has a separate source recipe and dependency-closure installer. Its updater locks the selected Git commit and recomputes the pnpm dependency hash. It does not substitute the desktop package. Because ZCode's CLI is released inside a larger monorepo, automatic source selection requires `channel: "preview"`; exact 40-character commit pins are supported.

`agentnix.lock.json` records application versions, source information, recipe revision/hash/path, dependency-file digests, outputs, pins, plugin commits and content hashes, and selected content snapshots. Build artifacts reside in adjacent `agentnix-artifacts/`. Full recipe snapshots are the supplementary build metadata; copying the JSON lock alone is insufficient.

## Transaction

1. Acquire nonblocking environment and shared-lockfile mutexes; recover any interrupted journal.
2. Resolve and stage the selected set without modifying active configuration.
3. Build every selected component and check startup.
4. Render candidate configuration; validate ownership/conflicts and run available native diagnostics in a private temporary HOME.
5. Commit owned files, lock metadata, and the active launcher pointer through a write-ahead journal.

Failure before commit leaves the active generation unchanged. A crash during commit is recovered on the next apply/rollback. Updates are serialized. A prepared declarative update commits lock metadata only; activation happens through the normal rebuild. `update --no-activate` provides the same staging behavior for managed mode.

When Nix reports a failed derivation, the CLI includes a `nix log /nix/store/…drv` command for inspecting its build log. It does not echo arbitrary subprocess output, which could contain sensitive configuration. Updater Python caches are removed before a recipe is locked or exported.

Native configuration diagnostics exist for Codex, Claude Code, Pi, OpenCode, MiMo, Gemini, Qwen, Kimi, and ZCode. They do not make model requests. omp and experimental DeepSeek Harness currently receive serialization and package startup checks; their configuration semantics require additional upstream-specific verification.

Pinned versions remain selected during updates. A CLI pin that conflicts with an explicit configuration `version` is rejected; edit the manifest or Nix configuration first. Stable releases are the default; set `channel: "preview"` deliberately. A missing release, changed package layout, failed dependency regeneration, incompatible host format, invalid hash, or failed native check stops adoption.

## Rollback and retention

`rollback --dry-run` previews the last transaction. `rollback` restores package launchers, lock metadata, owned configuration, and plugin registrations. Backups and GC roots retain previous generations. No automated pruning policy runs in this release; retained generations consume disk space. After reviewing what you no longer need, remove the corresponding private generation/artifact/GC-root data deliberately.

Rollback refuses to overwrite files changed since the recorded transaction. It does not revert application session databases, remote state, credentials, or session-data migrations. Repeated rollback toggles the last transaction, including a rollback itself; select older generations by reviewing the recorded transaction history rather than assuming a chronological decrement.

## Export

`export DESTINATION` writes a resolved managed-mode manifest, version lock, and verified recipe/content artifacts into a new directory. It requires every enabled application to be resolved, strips Home Manager runtime bindings, and disables schedules in the exported copy. It excludes credential contents, native sessions, runtime package bindings, and configuration backups. Supply referenced credentials separately. The export recreates the packages with Nix and may require network access if their store outputs are unavailable.

The export keeps external credential paths as references. Review those paths and local filesystem MCP arguments before sharing an export. Restoring with another global state directory requires an explicit `--state-dir`; an export does not silently choose where your existing installation lives.

## User-level timers

For standalone CLI configuration:

```json
{"updates":{"enable":true,"schedule":"daily","activate":true,"plugins":["superpowers"]}}
```

Apply installs owned service/timer links and starts the user timer when a systemd user session is available. Without one, it reports the required login/reload step. Disabling the schedule removes owned units and stops its timer. The scheduled configuration is the resolved snapshot from the last apply, including the selected profile. Reapply after changing the configuration. systemd timer availability is separate from ordinary Nix/package support.


`status --json` distinguishes `activeVersion` from `preparedVersion`; `version` remains the prepared lock version for compatibility. The separate active snapshot participates in transaction recovery and rollback. A plugin-only update retains the active application versions even if newer application versions have already been staged.

Resolved MCP definitions are retained in the lock. Export includes their exact catalog package flake revision, so restoring with a later CLI cannot silently select a newer catalog definition. Explicit external MCP executable paths still require the consumer to supply that executable; only packaged catalog servers have Nix-reproducible executables.


GitHub stable-release lookups fall back to the official `releases/latest` redirect when the REST API is rate-limited or temporarily unavailable. The redirect must resolve to a matching release tag in the same repository. Preview discovery still requires the API; it never silently substitutes a stable release. Network diagnostics distinguish HTTP errors/rate limits, TLS certificate verification, and connectivity failures without printing response bodies or credential-bearing URLs.

Qwen and Kimi stable discovery uses their official Git tag lists, filtered to the CLI's exact tag prefix and stable numeric versions. These repositories also publish other release streams, so the generic latest redirect can select a desktop or SDK release. Explicit version pins skip discovery. Qwen recipe updates pass the selected version directly to `nix-update`, including when pinning an older release.
