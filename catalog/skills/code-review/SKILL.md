---
name: code-review
description: Review a code change for actionable correctness, regression, and maintainability problems.
license: MIT
---

# Code Review

Read the changed behavior in its calling context. Prioritize demonstrable bugs, broken invariants, and missing failure handling over stylistic preferences.

For each finding, identify the concrete trigger, affected path, and observable consequence. Distinguish verified failures from uncertain hypotheses. Recommend tests that reproduce the risk rather than tests that copy the implementation.

Do not modify or publish changes during a review unless requested. State when no actionable findings remain, together with the practical limits of the review.
