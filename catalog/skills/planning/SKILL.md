---
name: planning
description: Plan a software change when requirements, interfaces, or acceptance criteria need to be settled before implementation.
license: MIT
---

# Planning

Inspect the relevant implementation and repository instructions before choosing an approach. Separate discoverable facts from product decisions. Resolve facts through inspection; ask about choices that materially change behavior.

Describe the final behavior, affected interfaces, compatibility constraints, and acceptance checks. Make rollback or migration explicit when persistent state changes. Match planning depth to the change; do not expand a small fix into an architecture rewrite.

Keep implementation authorization separate from design discussion. Respect the user's selected tools and deployment boundaries.
