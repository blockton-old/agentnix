# Changelog

## 0.1.0 — Initial release candidate

- Independent Linux flake, eleven optional AI CLI packages, Home Manager module, and starter templates.
- Python CLI with versioned manifests, profiles, explicit project overrides, capability reporting, runtime credential references, and private diagnostics.
- Managed and declarative version locks, exact upstream update preparation, generated dependency metadata, transactional activation, recovery, rollback, and reproducible export.
- Field ownership, explicit adoption, native configuration checks, conflict detection, and optional user timers.
- Optional MCP catalog, original skills/prompts, exact local/Git content snapshots, and pinned Superpowers host integrations.
- Offline tests and native Linux CI workflows. See the verification record for checks executed before publication and outstanding platform/live-provider validation.

### Publication review fixes

- Preserve exact declarative recipe locks and MCP catalog sources in portable exports.
- Separate active generations from staged versions; keep plugin-only updates from activating staged applications.
- Validate prompt artifacts, reject generated-path conflicts, and detect modified runtime/Qwen resources.
- Show basic configuration diffs and ownership conflicts with integrations enabled.
- Fix MCP response buffering, credential-reference merges, subprocess timeout cleanup, ARM fixtures, and Home Manager state-path quoting.

- Fix stable GitHub release discovery under anonymous API rate limits using the official latest-release redirect; provide specific, redacted network diagnostics.
- Build omp updates with the exact upstream nightly Rust toolchain and retain its pinned manifest source in reproducible exports.
- Remove updater bytecode caches from locked recipes and provide safe Nix build-log commands on failures.
- Extend the real upstream update check with omp's native smoke test and restoration of exports in a separate home.
- Resolve Qwen and Kimi stable CLI versions from their exact Git tag streams, accept scoped release tags in redirect validation, and preserve selected Qwen version pins during recipe updates.
