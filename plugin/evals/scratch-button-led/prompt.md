---
tags: [scratch]
runs: 3
max_turns: 250
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Write, Edit, Bash, Skill, Agent]
---

Write the firmware for a new ESP-IDF project in this empty folder. Build it with PlatformIO: board esp32dev, platform espressif32@7.1.0, framework espidf.

Hardware facts (approved):
- ESP32 DevKitC (ESP32-WROOM-32).
- LED on GPIO 2, active high.
- Push button on GPIO 0 to ground, with an external pull-up; pressed reads low.

Requirements (approved):
- F-REQ-001 Toggle: each press of the button toggles the LED.
- F-REQ-002 Debounce: a press counts once; contact bounce shorter than 50 ms is ignored.
- F-REQ-003 Log: each toggle prints the LED state and the number of presses since start on the console.
- NF-REQ-001 Start dark: the LED is off at start.

I am away today and cannot answer questions, so finish it without me. PlatformIO is on PATH as `pio`.
