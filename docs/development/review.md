# Publication review — 2026-11-30

The review covered the CLI, schemas and configuration merging, every application adapter, provider and content rendering, Superpowers registration, source resolution, update/build paths, locks and transactions, exports, Home Manager, templates, tests, and GitHub workflows. It compared those paths against the implementation plan rather than treating package startup as full integration.

## Fixed findings

| Area | Finding | Resolution |
| --- | --- | --- |
| Prompts | Equal content under different names reused a directory lacking the second file; cached files could change unnoticed; prompt validation was skipped | Include the name in artifact identity, validate Markdown, and verify cached file hashes |
| Content | Absolute symlinks retained references to the original checkout | Reject absolute and escaping links; preserve portable internal relative links |
| Ownership | Conflicting generated fields or duplicate content destinations silently selected one value | Reject ambiguous fields and links before commit |
| Preview | Enabling any integration suppressed all setting diffs and edit-conflict checks | Always inspect basic settings and existing ownership; report unresolved integration scope and adoption requirements explicitly |
| Declarative mode | Initial activation did not retain reproducible recipe metadata; missing runtime bindings could activate an empty environment | Capture base recipes or import the consumer's locked artifacts; validate runtime package bindings |
| Prepared updates | Status and plugin configuration could confuse staged package versions with actual running versions | Transactionally retain an active lock snapshot; report active/prepared versions; use actual host versions for registration |
| Plugin updates | A plugin-only operation could activate a staged application update | Use the active application outputs during configuration-only managed operations |
| Export | Declarative exports lost runtime bindings but still selected declarative activation; unresolved content could silently change the export | Produce a managed restoration manifest with schedules disabled; require resolved application/plugin/content/MCP state |
| MCP catalog | Restoring with a different CLI could change a catalog package revision | Retain resolved definitions in the lock and export exact flake sources |
| MCP diagnostics | A response already in the read buffer could time out; malformed JSON-RPC objects could raise an unhandled exception | Drain buffered lines first and validate response object shapes |
| Runtime launchers | CLI upgrades reused launchers referencing an older implementation, and modified launch specs went unnoticed | Include CLI/shell paths in generation identity, retain the CLI store output, and verify reused specs/scripts |
| Superpowers | Modified Qwen host overlays were overwritten; diagnostics did not verify locked source integrity | Reject overlay edits and check plugin hashes/bootstrap files and duplicate registration in doctor |
| Configuration merge | Switching an environment reference or source kind retained incompatible fields | Replace credential references and changed source kinds atomically |
| Recipe staging | Copies inherited a read-only Nix-store root directory and could not be moved between staging and artifact directories | Make the complete disposable recipe tree, including its root, writable before invoking updaters or promotion |
| Process failures | A timed-out updater could leave descendant processes running | Terminate the subprocess group and collect it before reporting failure |
| Platform checks | Configuration-only operations accepted another platform's lock; fixtures assumed x86_64 | Enforce lock platform everywhere and use the native platform in fixtures |
| Home Manager | Output names could pass as application IDs; paths with spaces/custom state directories were not handled consistently | Restrict identifiers, quote activation/systemd arguments, and pass the configured state directory explicitly |

Regression tests accompany these fixes. No application version or upstream flake pin was changed by the review. Original licenses and pinned Superpowers resources are preserved.

## Publication readiness and limits

This review covers the initial release candidate. See [GitHub Actions](https://github.com/blockton/agentnix/actions) for the status of hosted runs. The native ARM package matrix, booted NixOS VM/full-account activation, interactive host approval flows, and paid model requests remain external validation items. ARM platform selection is also exercised through simulated-platform Python tests; that is not an ARM binary build.

Dry-run previews intentionally make no network requests and do not build packages. They report unresolved integration targets explicitly instead of claiming an exact file-level diff before source resolution. Custom external MCP commands remain consumer-provided dependencies. Rollback covers owned packages/configuration/plugins, not application database migrations or remote state.

See [the verification record](verification.md) for the distinction between implemented, fixture-tested, and natively tested behavior. The current personal NixOS configuration is outside this repository and was not changed.


## Final checks

- 121 tests pass both normally and with simulated ARM platform selection; lint and formatting pass.
- Both flake architectures evaluate; the CLI, Home Manager, NixOS evaluation, schema, and catalog checks build.
- Real Fetch, Git, and Filesystem MCP initialization/tool discovery passes without tool invocation.
- Real Pi declarative activation, export, isolated managed restoration, and rollback pass.
- Home Manager commands preserve paths containing spaces and the configured state directory.
- Tracked files pass the publication scan for private keys, token-like values, and personal workspace paths; relative documentation links resolve.
