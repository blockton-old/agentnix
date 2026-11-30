# Adding or changing an application

1. Verify the official CLI project and executable. Keep desktop products separate.
2. Prefer the pinned llm-agents recipe; otherwise add a reproducible recipe under `nix/packages/` and export it on both Linux architectures.
3. Add its focused `agents/<id>/adapter.py` metadata and registry entry. Check global/project paths against the pinned version, not ancestry from another CLI.
4. Add release resolution and a real updater that regenerates all relevant hashes and dependency files. Verify exact version selection, including a downgrade/pin, without moving this repository's flake inputs.
5. Implement only verified provider, MCP, prompt, skill, and plugin mappings. Advertise missing capabilities as unsupported. Add a non-model native diagnostic when available.
6. Test configuration preservation, disabled scope/feature errors, startup, staged build failure, and rollback. Add host-version boundary fixtures where formats differ.
7. Update the capability matrix, adapter notes, CI package list, and verification record. Record tested behavior separately from expected support.

For Superpowers, require the actual pinned upstream host manifest and bootstrap resources. Native plugin discovery and a plain skill directory are different acceptance criteria. Never add an installer that resolves an unpinned moving branch at application startup.

The package CLI's source APIs can be exercised with `tests/integration/test_updates.py`'s failure-injection pattern. Native startup checks use an isolated HOME and no provider credentials. Optional live tests require an explicitly supplied account and belong outside ordinary pull-request CI.
