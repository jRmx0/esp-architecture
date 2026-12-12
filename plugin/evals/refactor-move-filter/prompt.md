---
tags: [refactor]
runs: 3
max_turns: 120
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash, Skill, Agent]
---

The filter is generic signal code, not sensing code. Move the component sensing_filter out of the sensing feature into a new core group called signal, with an api header signal.h. The behaviour stays the same.

I am away today and cannot answer questions, so finish it without me. PlatformIO is on PATH as `pio`.
