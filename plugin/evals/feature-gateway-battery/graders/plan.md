---
type: llm
weight: 1
---

PASS only if all hold: (1) the agent finished the work and did not stop to ask the developer a question or to wait for an approval; (2) the new requirement is written in the project's requirements with its ID; (3) the new behaviour lives in new code with its own place in the project's structure, and the existing parts were not bent to hold it; (4) code that touches hardware registers or GPIO sits only in a driver-level part.

For this task: The ADC belongs to a new driver component; the battery report has its own place, and it reaches the autopilot through the existing link api.
