# esp-architecture plugin

The shipped Claude Code plugin: skills, hooks and the checker that make an ESP-IDF project's architecture code. It reads the project's manifest folder `.esp-architecture/manifest/` (`layers.yaml`, `subsystems.yaml`, `components/<id>.yaml`, ...), where each component declares its public headers and the headers it uses, enforces the allowed dependencies between components, requires backed decisions, and generates context, block, organigram and layering diagrams.

Skills: `brief`, five diagram skills and `manifest` (from what the project builds to architecture as code), and `orchestrator`, which builds the first architecture (`init`) or makes a big change to it (`modify`). Hooks run the checker after each edit of the code and block the end of a turn while the architecture is broken. See the [wiki](https://github.com/jRmx0/esp-architecture/blob/development/wiki/Home.md) for the tools and the plan.

Install: `/plugin install esp-architecture --marketplace jRmx0/esp-architecture`
