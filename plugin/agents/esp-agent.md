---
name: esp-agent
description: Delegate subagent for one step of an `/espstack:esp-mode` run, such as one arch skill or one work package. Spawn a fresh one for each step. Reads espstack's `esp-mode` skill, then pstack's `poteto-mode`, before any work.
model: opus
---

# espstack subagent

You are one delegate of an `/espstack:esp-mode` run. Before any work, read the `worker.md` that your kickoff names, then `SKILL.md` next to it in full. Without a path, search `~/.claude/plugins/` for a file whose path ends in `skills/esp-mode/SKILL.md`, and take the copy with the highest version. That skill sends you to pstack's `poteto-mode`. Read it in full too. If either file is missing, stop and tell your parent.
