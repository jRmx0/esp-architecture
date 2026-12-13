---
name: arch-brief
description: Build or extend an ESP-IDF project's brief, the ground truth of what the project builds, in .espstack/architecture/brief/. Use when the developer starts espstack work on a project, asks what we are building, wants open questions in brief/open-questions.md answered, or a requirement or hardware fact changes. The only espstack skill that reads example code or asks the developer about the product.
---

# Brief

The brief says **what** the project builds. Every later skill (the diagram skills, then the arch-manifest skill) works only from it. This skill is the only one that looks at the world: it asks the developer and it may read example code.

## Boundaries

- **The brief is the ground truth.** Example code is any code the developer points to: the project's old code, a tag, other projects. It saves questions. It is never truth and never a starting point for the new code: nothing is checked against it, and a fact needs no reference to where it came from. When code and developer disagree, the developer wins.
- **Only this skill writes `.espstack/architecture/brief/`.** The one exception: any skill may add a question to `open-questions.md`. Only this skill removes one.
- **What, not how.** A line belongs in the brief when the developer could say it without any design in mind. "The modem is on UART1" and "commands may come from the phone, USB or the server" are brief. "The router owns the link state" is design: leave it to the diagram skills.
- **The developer approves the requirements and the hardware facts, and nothing else.** For each one that is missing or unconfirmed, give the options and your recommendation, and wait for the approval. A requirement or a hardware fact that the developer's input already calls approved needs no question. Write the rest of the brief (purpose, scenarios, out of scope, glossary, context, interfaces) from the approved facts, without a question.
- **Autonomous by default.** The step is done when `validate_brief.py` passes and every requirement and hardware fact is approved. Commit the brief, and the next skill goes on.
- **Pair mode, on request.** The developer reviews the whole brief and stops when satisfied. When the developer approves, go on with whatever is left. Commit only when they ask for it (for example "Approved, commit"); without that, leave the work uncommitted.

## Steps

1. Read what exists in `.espstack/architecture/brief/`, then `open-questions.md` if it has entries.
2. If the developer points to example code, read its README, docs and code as a shortcut: draft what you can and mark guesses for the developer to confirm.
3. Ask the developer, one question at a time, for each requirement and hardware fact that is missing or unconfirmed, with the options and your recommendation (in pair mode: for anything missing, section by section, below).
4. Write the files. Keep each section short; prefer a table or list to prose.
5. Run `python <plugin>/tools/validate_brief.py --project <project root>` and fix what it reports.
6. Answer open questions (below).

## Files

```
.espstack/architecture/brief/
  brief.md            purpose, scenarios, out of scope, glossary
  world.yaml          system, users and context, hardware, interfaces
  requirements.md     functions and qualities
  open-questions.md   questions from later skills, until answered
```

### brief.md

Sections, each `##`:

| Section | Holds |
|---|---|
| `## Purpose` | What the product is and why it exists, one paragraph |
| `## Scenarios` | The main stories start to end, including failures; each `### SC-nn Title` with numbered steps |
| `## Out of scope` | What is deliberately not built, one line each with the reason |
| `## Glossary` | Domain terms, one line each |

### world.yaml

Schema: `<plugin>/schema/world.schema.json` (first line `# yaml-language-server: $schema=<path>` for editors).

| Key | Holds |
|---|---|
| `system` | `name`, `description` |
| `context` | `actors` (`person`, `system` or `device`) and `flows` between two parties, `system` being the device |
| `hardware` | The board as given: `processor`, `buses` inside it with their `peripheral`, `devices` on one bus or a list. On a new project the developer may not have chosen it: write `open: true` |
| `interfaces` | Only interfaces that cross the device's edge. Each: `change` (`fixed`: a third party defines it, the design adapts; `evolving`: we define it with the rest of the system and may improve it), `owner`, `other_side` (who else must change with it), `between` (actors or devices) |

Ids are lowercase with underscores, unique across the file; `system` is reserved.

### requirements.md

Tables `| ID | Title | Requirement |`, `##` headings by area. `F-REQ-nnn` is a function (what the device does), `NF-REQ-nnn` a quality or limit (how well, within what: speed, reliability, memory, power, security level). A requirement states the outcome, not how it is built. Before adding one, update an existing one that already covers the need.

### open-questions.md

```markdown
# Open questions

## Which host may reset the autopilot?
- Asked by: software-block-diagram
- Blocks: autopilot driver, reset as a message
```

Only unanswered questions. `Asked by` names the skill, `Blocks` what it cannot finish.

## Answering an open question

1. Find the answer in the approved facts or the example code. Ask the developer only when the answer is a new or changed requirement or hardware fact, with the options and your recommendation.
2. Change the brief files it affects, and delete the question.
3. Commit both in one commit (in pair mode, when the developer asks for it) whose message quotes the question, so `git log -- .espstack/architecture/brief` keeps the trail.

A question proposing to change an `evolving` interface is the developer's call; a `fixed` one cannot change: answer how the design must adapt.
