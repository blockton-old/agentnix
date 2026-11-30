# Verification record

This record distinguishes implemented behavior, local checks, and checks still required before a production release. Tests ran on x86_64 Linux with Nix 2.34.9 during initial implementation on 2026-11-29. No paid model requests or user credentials were used. Personal NixOS configuration was not modified.

## Automated checks

- 144 Python tests pass. These cover configuration precedence and partial overrides, schemas, credential references, native configuration fixtures, file adoption, preservation of unrelated settings, external-edit conflicts, plugin registration, removal, and rollback.
- Transaction tests cover failed resolution/build/startup checks, corrupted hashes, interrupted commits, concurrent writers, mode ownership, source pinning, exports, and recovery. These failure cases use controlled fixtures; they are not a claim that every possible Nix or operating-system failure was reproduced.
- A local MCP fixture completes initialization and tools discovery. Invalid JSON and timeouts are tested. The catalog package executable names are checked by Nix evaluation; all remote MCP services were not contacted.
- Exact-version update hooks are tested for primary package selection without rewriting unrelated dependency versions.
- Ruff lint and formatting pass. JSON schemas validate. Flake outputs evaluate for both `x86_64-linux` and `aarch64-linux`.

## Package and Home Manager checks

| Application | Pinned version | x86_64 startup |
| --- | --- | --- |
| Codex CLI | 0.172.0 | Passed |
| Claude Code | 2.1.332 | Passed |
| Pi | 1.7.0 | Passed |
| omp | 19.2.1 | Passed |
| ZCode CLI | 0.18.0 | Passed |
| MiMo Code | 0.1.18 | Passed |
| DeepSeek Harness | 0.2.2-rc.5 | Passed; experimental |
| OpenCode | 1.19.6 | Passed |
| Gemini CLI | 0.71.1 | Passed |
| Qwen Code | 0.29.0 | Passed |
| Kimi Code | 2.8.1 | Passed |

Ten packages were realized from the pinned upstream recipes, using the upstream binary cache where available. ZCode CLI was built from its separate source recipe; `--help`, `doctor --json`, and loading its TUI module passed. Startup does not establish provider access, every interactive feature, or compatibility with earlier and later upstream releases.

Home Manager credential checks accept environment/file references and reject literal key settings and Nix-path credential contents. The management CLI and standalone Home Manager activation package build. The NixOS/Home Manager module graph evaluates, including the system toplevel derivation. The agentnix activation step was also exercised in an isolated Home Manager home with Pi and Superpowers. The complete Home Manager activation script was not run against the user's account, and a NixOS VM was not booted.

## Direct upstream update

A managed Claude Code environment was changed from 2.1.332 to the explicitly requested upstream 2.1.330 without changing this project's revision. The updater regenerated its recipe metadata, built and checked the selected package, and activated the new generation. The resulting consumer lock also evaluated through `lib.packagesFromLock` as version 2.1.330. This exact-version downgrade deliberately tested pinning as well as independent upstream resolution.

Other update families have recipe/hook tests and startup coverage, but have not all completed a real network update in this workspace. The manual upstream workflow exists to exercise each family against a specified release. Breaking upstream recipe changes must stop adoption rather than bypassing hash or startup checks.

## Superpowers 7.0.2

The artifact is pinned to commit `22f0b463e7a5e579904dd6211a520321035526f7` and its NAR hash. Registration, idempotence, preservation of other plugins, removal, and rollback have fixtures for all seven native hosts.

| Host | Additional native check performed |
| --- | --- |
| Codex | Plugin inventory lists the installed, enabled plugin |
| Claude Code | Plugin inventory lists the installed, enabled plugin |
| Pi | Package inventory and RPC command discovery find Superpowers skills; startup extension loads without a startup error |
| OpenCode | Debug configuration loads the plugin and exposes its skills path |
| Gemini | Extension inventory finds the extension, context, and skills |
| Qwen | Extension inventory finds the extension and skills; generated registration preserves upstream session hooks |
| Kimi | Installed registry matches the inspected native schema; native doctor accepts the candidate configuration |

Kimi's interactive session bootstrap was not exercised. Inventory checks do not prove that a model follows every workflow. Host trust prompts, hook approvals, restarts, and live sessions remain host-controlled. OpenCode V2 differences have fixtures; the native discovery check used the pinned V1 package.

## Outstanding external validation

- Native ARM package builds and startup checks: configured in GitHub Actions, not run locally.
- GitHub-hosted workflow execution: requires publishing this repository.
- A booted NixOS VM and complete standalone Linux account activation.
- Live provider requests with explicitly supplied credentials, authenticated remote MCP services, and interactive plugin approval flows.
- Application session-data migration behavior across upgrades. Rollback restores managed packages and configuration, not arbitrary application data migrations.

Use the capability matrix and these results together. An implemented adapter or successful package startup is not a claim of complete application integration.


## Publication review (2026-11-30)

The second review added regression coverage for prompt cache collisions and corruption, conflicting generated fields/content paths, dry-run ownership checks, declarative lock bootstrap and portable export, active versus prepared versions, plugin-only activation boundaries, launcher upgrades and tampering, Qwen overlay edits, runtime-reference merges, buffered/malformed MCP responses, and updater subprocess cleanup. The fixtures no longer assume an x86_64 host. See [the review report](review.md) for findings, fixes, and remaining release checks.


The final review build passed the packaged 121-test suite, standalone Home Manager build, NixOS module evaluation check, schemas, and MCP catalog check. Native Fetch, Git, and Filesystem MCP packages completed real initialize/tool-discovery handshakes (1, 14, and 16 tools respectively), without invoking those tools. A real Pi 1.7.0 environment completed declarative bootstrap, export, restoration in a separate managed home, and rollback. Home Manager activation/timer evaluation also verified quoted paths containing spaces and an explicit custom state directory. The same 121 Python tests pass with simulated ARM platform selection; native ARM builds remain pending.


## GitHub rate-limit fix

A live omp lookup reproduced HTTP 403 with `X-RateLimit-Remaining: 0`. Stable lookup now falls back to the official GitHub latest-release redirect and successfully resolves omp 19.3.0 with both system and Nix-packaged CA certificates. The CLI build and 133 tests pass, including rate-limit fallback, preview isolation, redirect validation, and redacted TLS/network diagnostics. This verifies release discovery; a full omp 19.3.0 compilation was not part of this lookup fix.

## Full omp update (2026-11-30)

A real stable update from omp 19.2.1 to 19.3.0 completed in isolated HOME and XDG directories using the packaged CLI. These environments shared the Nix store but did not use the user's application configuration, sessions, or credentials.

The first attempt exposed an upstream recipe incompatibility: stable Cargo rejected the release's nightly-only configuration. That failed build preserved the previous lock and active 19.2.1 generation. The compatibility adapter now uses the release's declared `nightly-2026-11-08` toolchain. A pinned, hash-verified Rust overlay and the exact toolchain metadata are included in the consumer recipe and export.

The completed checks were:

- Direct upstream discovery and regeneration of source and dependency metadata.
- Full x86_64 Nix build, including native add-on compilation, executable bundling, and the recipe's installation checks. The uncached build phase took approximately 54 minutes with two build jobs.
- Activation of 19.3.0, native version output, and `omp --smoke-test` returning `smoke-test: ok`.
- `doctor --json` reporting no findings.
- Export and restoration in another private home, followed by another successful native smoke test.
- Declarative `lib.packagesFromLock` evaluation of the export producing version 19.3.0 and the same Nix output as the managed build.
- Rollback restoring the previous lock entry, active version, and executable reporting 19.2.1.
- The project's `flake.lock` remaining unchanged throughout both isolated test runs.

The updated recipe also evaluates for aarch64 Linux; native ARM compilation remains untested locally. The packaged CLI's 138 tests and Ruff checks pass. Regression coverage includes the toolchain recipe adaptation, safe build-log hints, and removal of updater bytecode caches before locking or exporting a recipe. These checks do not establish live provider access or reversal of application session-data migrations.


## Other-agent preflight (2026-11-30)

The other ten applications were checked using the actual resolver and recipe-update code in private HOME/XDG directories. No application build, activation, or native startup check was requested in this pass. Updater helpers and source/dependency fetchers could run. Completed candidates were evaluated with import-from-derivation disabled for both Linux architectures and passed to `nix build --dry-run --no-link` on x86_64.

Preparation was bounded to 90 seconds per subprocess, with a follow-up allowance of 180 seconds for the three incomplete candidates. A bounded stop is not a successful metadata or runtime validation.

| Agent | Selected version | Result |
| --- | --- | --- |
| codex | 0.172.0 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed |
| claude-code | 2.1.332 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed |
| pi | 1.7.0 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed |
| zcode | 0.18.0-unstable-a4b4445 | Discovery and updater startup passed; metadata fetch hit the time limit; candidate build plan unverified; exact commit test |
| mimo | 0.1.18 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed |
| deepseek-harness | 0.2.2-rc.5 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed; explicit preview test |
| opencode | 2.4.3 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed |
| gemini | 0.71.1 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed |
| qwen | 0.29.1 | Discovery and updater startup passed; metadata fetch hit the time limit; candidate build plan unverified |
| kimi | 2.8.1 | Recipe preparation, both-architecture evaluation, and x86_64 dry-run passed |

OpenCode's recipe metadata changed from 1.19.6 to 2.4.3. For the other seven completed preflights, the selected versions matched the base recipe, so this exercised the up-to-date updater path, not regeneration for a newer release. DeepSeek's stable default correctly rejected a prerelease; ZCode's stable default correctly required an exact commit or preview selection. No user settings were changed to enable previews.

Live redirect probes exposed separate release streams: Kimi's latest redirect selected its desktop application, and Qwen's latest redirect did not match the CLI prefix. Stable resolution now uses official Git tags filtered to each CLI's exact prefix. Live checks selected Kimi 2.8.1 and Qwen 0.29.1 after the fix. Scoped release-tag validation was also corrected. Qwen's latest-only custom updater is bypassed in favor of `nix-update --version` with the selected version, preserving explicit pins.

The packaged management CLI builds with all 144 tests passing. Ruff and whitespace checks pass. These preflights do not establish that the newly selected agent versions compile, start, accept configuration, or support plugins at runtime. Qwen and ZCode still require completion of their metadata-fetch phase before their candidate build plans can be validated.
