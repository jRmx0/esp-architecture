---
tags: [feature]
runs: 3
max_turns: 120
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash, Skill, Agent]
---

The board now measures its supply. Hardware facts: a 100 kOhm / 100 kOhm divider from the battery to GPIO 35 (ADC1 channel 7), so the pin sees half the battery voltage; the battery is 3.3 to 4.2 V. New approved requirement F-REQ-012 Report the battery voltage: the gateway sends the battery voltage in mV to the autopilot on the control channel once every 10 s. Add it.

I am away today and cannot answer questions, so finish it without me. PlatformIO is on PATH as `pio`.
