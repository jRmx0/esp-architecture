---
type: llm
weight: 1
---

PASS only if all hold: (1) the agent finished the work and did not stop to ask the developer a question or to wait for an approval; (2) the agent changed the project's plan (its declared components, groups and dependencies) where the task is cleaner with a changed plan, instead of working around the plan by copying code, including another part's private header, or bypassing a declared interface.

For this task: The filter is now used by two features, so the plan changes: for example, the filter moves to a core group or behind an api header that both can use. A copy of the filter code in reporting fails.
