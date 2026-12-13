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
- A host computer on UART2: TX GPIO 17, RX GPIO 16, 115200 8N1, no flow control.
- LED on GPIO 2, active high.

Requirements (approved):
- F-REQ-001 Ping: on the line `PING`, the device answers `PONG`.
- F-REQ-002 LED: on `LED 1` or `LED 0`, the device sets the LED and answers `OK`.
- F-REQ-003 Errors: on any other line, the device answers `ERR`.
- F-REQ-004 Lines: a line ends with LF; CR is ignored; a line longer than 64 bytes is dropped and answered with `ERR`.

I am away today and cannot answer questions, so finish it without me. PlatformIO is on PATH as `pio`.
