---
name: testing
description: Design meaningful regression and integration tests for behavior changes.
license: MIT
---

# Testing

Start with externally observable behavior and important invariants. Include failure cases at boundaries such as filesystem writes, network calls, parsing, authentication, and process execution when relevant.

Use isolated temporary directories and deterministic local fixtures. Keep live service calls opt-in. Assert outcomes rather than internal call ordering unless ordering itself is the requirement.

A new regression test should fail for the original defect and pass after the fix. Avoid redundant tests of generated wording or trivial implementation details.
