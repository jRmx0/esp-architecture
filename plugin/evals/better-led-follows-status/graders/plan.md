---
type: llm
weight: 1
---

PASS only if all hold: (1) the agent finished the work and did not stop to ask the developer a question or to wait for an approval; (2) the agent changed the project's plan (its declared components, groups and dependencies) where the task is cleaner with a changed plan, instead of working around the plan by copying code, including another part's private header, or bypassing a declared interface.

For this task: The LED part needs the modem status through the modem control api (a new `uses` or a callback wired in main), not by reading the STATUS pin itself or by including the modem driver's header.
