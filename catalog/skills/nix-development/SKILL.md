---
name: nix-development
description: Implement and debug Nix flakes, derivations, and Home Manager modules with reproducible inputs.
license: MIT
---

# Nix Development

Inspect the flake lock and existing packaging helpers before choosing a builder. Pin sources and dependency hashes, and keep network resolution outside ordinary pure evaluation.

Do not place secrets in Nix strings, derivations, or generated store files. Preserve the distinction between immutable configuration and mutable login or session state.

Validate evaluation separately from builds and runtime checks. Test the affected platform and report unsupported or untested architectures precisely. Do not activate a user's system as part of package verification unless requested.
