---
name: build-flash
description: Build an ESP-IDF project, run its host tests, flash a board and read its serial log, without an interactive monitor.
disable-model-invocation: true
---

# Build and flash

Project facts come from the project, never from this skill. Board facts (pins, boot wiring, ports) come from the esp-knowledge hub: link the hub section, never copy the fact. Read the environments in `platformio.ini` and the tool paths, the board's port and the fallbacks in the project's `CLAUDE.md`. If the port is not written down, list the ports and take the one board that is plugged in. With two or more, do not flash. Report the ports and go on with the build and the tests.

## Steps

1. Build. With PlatformIO, `pio run -e <env>`. Otherwise `idf.py build`.
   PlatformIO builds from the gitignored `sdkconfig.<env>` when it exists, not from `sdkconfig.defaults`. If the build asks for a file or option that `sdkconfig.defaults` no longer has, move `sdkconfig.<env>` aside and build again.
2. If the project has host tests, run them, for example `pio test -e native`.
3. Flash only after both pass. With PlatformIO, `pio run -e <env> -t upload --upload-port <port>`. Otherwise `idf.py -p <port> flash`.
4. Read the log with `<python> -I -u <tool> <port> [seconds] [--until TEXT]`. `<tool>` is the absolute path of `tools/serial_log.py` two folders above this file. `<python>` is PlatformIO's own Python, which has pyserial: `~/.platformio/penv/Scripts/python.exe` on Windows, `~/.platformio/penv/bin/python` elsewhere. Without PlatformIO, use the Python of ESP-IDF. Never run `idf.py monitor` or `pio device monitor`: they wait for keys and never end. Opening the port resets the board, so the log starts at boot. When the change prints a line on success, pass that line to `--until`.
5. Report what you flashed: the environment, the commit, any uncommitted changes and the port. Quote the log lines that prove the change works or show that it fails.
