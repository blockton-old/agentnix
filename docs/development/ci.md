# CI and release preparation

`ci.yml` runs offline Python tests, formatting, both-system flake evaluation, and native CLI/schema/Home Manager checks on x86_64 and ARM Linux runners. Its NixOS check evaluates the full NixOS/Home Manager module graph; it is not a booted VM test.

`packages.yml` builds each of the eleven applications separately on both native runner architectures, with isolated startup checks. It runs weekly and manually. The workflow explicitly opts into the documented Numtide cache; consumers do not inherit that choice silently.

`upstream-smoke.yml` is manual and accepts an exact application version or `latest`. It installs a base environment, resolves/builds the requested version, checks native startup (omp uses its full worker/dashboard smoke test), exports, rolls back, restores the export in another private home, and checks that this repository's `flake.lock` did not change. The selected release must differ from the base version to exercise the transition. It uses no model credentials. Network and upstream packaging changes can fail this test independently of offline tests.

Before tagging a release:

1. Run offline CI and the native package matrix; inspect architecture-specific failures.
2. Re-run affected native plugin discovery and configuration diagnostics.
3. Run an exact upstream update for every updater family changed by the release.
4. Update the verification record and changelog with actual results.
5. Review the tree for personal data, credentials, unpinned artifacts, and third-party license changes.
6. Publish the Git repository and tag intentionally. No workflow publishes a package or modifies a user's configuration automatically.

To update the project's base recipe/catalog revisions, change `flake.lock` deliberately and update corresponding exact revisions/hashes in `catalog/recipes`, `catalog/mcp`, and `catalog/plugins`. Updating the ZCode input also requires resolving its pnpm hash and rebuilding. Runtime consumer updates are a separate mechanism and do not require this maintenance step.
