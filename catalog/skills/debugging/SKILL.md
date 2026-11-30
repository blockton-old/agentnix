---
name: debugging
description: Diagnose reproducible software failures and verify a focused fix.
license: MIT
---

# Debugging

Establish the observed failure and expected behavior. Capture the smallest useful reproduction before changing code. Trace the failing input across boundaries; test one causal hypothesis at a time.

Preserve unrelated user changes. Fix the cause at the appropriate layer and check both the failing scenario and an adjacent success scenario. For concurrency or state corruption, include ordering and recovery in the reproduction.

Report what was reproduced, what changed, and what remains unverified. Do not call a failure fixed solely because a process starts.
