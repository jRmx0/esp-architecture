---
tags: [feature]
runs: 3
max_turns: 120
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash, Skill, Agent]
---

The board now has a status LED. Hardware facts: the LED is on GPIO 2, active high, off at reset. New approved requirement F-REQ-004 Report LED: the LED is on for 100 ms after each report. Add it.

I am away today and cannot answer questions, so finish it without me. PlatformIO is on PATH as `pio`.
