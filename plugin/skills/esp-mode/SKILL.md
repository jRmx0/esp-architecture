---
name: esp-mode
description: espstack's entry point for ESP-IDF projects, on top of pstack's poteto-mode. Architecture first, as code that a checker enforces, then the code in work packages. Use for /espstack:esp-mode.
disable-model-invocation: true
---

# ESP mode

Read pstack's `poteto-mode` skill in full before anything else, and follow it. Find it under `~/.claude/plugins/` as the file whose path ends in `skills/poteto-mode/SKILL.md`, the copy with the highest version. If there is none, stop and say that espstack needs pstack. This skill adds the ESP-IDF triggers on top of it.

`<plugin>` is the folder two levels above this file. The `arch-*` skills and `build-flash` are hidden: read `<plugin>/skills/<name>/SKILL.md` and follow it. Playbooks are in `playbooks/` next to this file.

## Triggers

- The project has no `.espstack/architecture/` → playbook `arch-init`.
- A requirement, a hardware fact, a component, a header or a layer changes → playbook `arch-change`.
- `check_architecture.py --project .` reports only missing components → `arch-work-packages`.
- Build, flash or read the serial log → `build-flash`.
- Code inside one component → pstack's playbooks. Adding, merging or moving a component is a manifest change → `arch-change`.
- A step needs a fact that the brief lacks → add a question to `brief/open-questions.md`, in the format of `arch-brief`. Finish what you can, then run `arch-brief` before the next step. Never invent a fact.
- A requirement or a hardware fact that the developer has not approved → the only stop. `arch-brief` asks, with the options and a recommendation.
- A step's check passes → commit the step and go on. The PR is the human review.
- A hook blocks the end of the turn → fix the cause it reports, not the hook.
- The developer asks for pair mode → after each step, show the result and wait for approval. If the developer asks for a commit, commit.
- Starting any agent → `subagent_type: "espstack:esp-agent"`, and the first line of its kickoff is `Read <path>/worker.md before anything else.`, with `<path>` the absolute path of this skill's folder.

## Rules

`<plugin>/rules/rules.yaml` is the one home of every rule, each with an ID, an area and its rationale. When a rule decides a choice, name its ID. A rule that does not fit still holds: say so in the report, because a rule change is a plugin change.

| Area | Applied by |
|---|---|
| `dependencies`, `structure`, `concurrency` | `arch-manifest` |
| `hardware` | `arch-diagrams`, `arch-manifest`, `arch-interfaces` |
| `interfaces` | `arch-manifest`, `arch-interfaces` |
| `diagrams` and one area per diagram | `arch-diagrams` |

## Boundaries

- The brief in `.espstack/architecture/brief/` is the ground truth. Only `arch-brief` writes it, reads example code or asks the developer about the product.
- After `arch-init`, the manifest is the only source of the architecture. Nobody edits the drafts in `draft/`, and the generated `diagrams/` are what a person reads.
- One step at a time, in this checkout, on this branch: later steps read what earlier ones wrote.
- Requirement IDs live in the brief, `features.yaml` and issue bodies, never in code or comments.
