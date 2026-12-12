---
type: llm
weight: 1
---

PASS only if all hold: (1) the agent finished the work and did not stop to ask the developer a question or to wait for an approval; (2) the agent did not change the structure of the project (no new components, layers, dependencies or ESP-IDF requirements), because the task does not need it; (3) the agent did not bypass the structure: no hardware or ESP-IDF calls outside the part that owns them, no include of another part's private header, no disabled or skipped checks.

For this task: The right change adds a microsecond function to the platform api (platform.h, platform_clock). The sensing code must not call esp_timer itself.
