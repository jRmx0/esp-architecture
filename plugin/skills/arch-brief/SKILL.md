---
name: arch-brief
description: Build or extend an ESP-IDF project's brief, the ground truth of what the project builds, in .espstack/architecture/brief/, and answer its open questions.
disable-model-invocation: true
---

# Brief

The brief says what the project builds. Every later step works only from it.

- Example code is any code the developer points to: the project's old code, a tag, other projects. It saves questions. It is never truth and never a starting point for the new code. When code and developer disagree, the developer wins.
- If the developer can say a line without any design in mind, it belongs in the brief. "The modem is on UART1" is brief. "The router owns the link state" is design.
- A hardware fact that the esp-knowledge hub holds is a link to its section, `https://github.com/jRmx0/esp-knowledge/blob/main/<file>.md#<anchor>`, never a copy. `hub_links.py check` keeps the link whole.
- The developer approves each requirement and hardware fact. Ask one at a time, with the options and your recommendation. A fact that the developer's input already calls approved needs no question. Write the rest of the brief from the approved facts, without a question.

## Steps

1. Read what exists in `.espstack/architecture/brief/`.
2. If the developer points to example code, read it, draft what you can and mark the guesses.
3. Ask for each requirement and hardware fact that is missing or unconfirmed.
4. Write the files below. Prefer a table or a list to prose.
5. Answer the open questions (below).
6. Run `python <plugin>/tools/validate_brief.py --project <project root>` and fix what it reports.

## Files

| File | Holds |
|---|---|
| `brief.md` | `## Purpose` (one paragraph), `## Scenarios` (each `### SC-nn Title` with numbered steps, failures included), `## Out of scope` (one line each, with the reason), `## Glossary` |
| `world.yaml` | Schema `<plugin>/schema/world.schema.json`. `system` (`name`, `description`). `context`: `actors` (`person`, `system` or `device`) and `flows`, where `system` is the device. `hardware` as given: `processor`, `buses` with their `peripheral`, `devices`. Not chosen yet: `open: true`. `interfaces` that cross the device's edge, each with `change`, `owner`, `other_side` and `between` |
| `requirements.md` | Tables `\| ID \| Title \| Requirement \|` under `##` areas. `F-REQ-nnn` is a function, `NF-REQ-nnn` a quality or limit. State the outcome, not how it is built. Update an existing requirement before you add one |
| `open-questions.md` | Only unanswered questions |

Ids in `world.yaml` are unique snake_case, and `system` is reserved. An interface's `change` is `fixed` (a third party defines it, and the design adapts) or `evolving` (we define it and can improve it).

Any step can add an open question in this format:

```markdown
## Which host may reset the autopilot?
- Asked by: arch-diagrams
- Blocks: autopilot driver, reset as a message
```

## Answering an open question

1. Find the answer in the approved facts or the example code. Ask the developer only for a new or changed requirement or hardware fact.
2. Change the brief files it affects, and delete the question.
3. Commit both in one commit whose message quotes the question, so `git log -- .espstack/architecture/brief` keeps the trail.

A question that proposes to change an `evolving` interface is the developer's call. A `fixed` interface cannot change: answer how the design must adapt.
