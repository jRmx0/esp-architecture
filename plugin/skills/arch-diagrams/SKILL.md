---
name: arch-diagrams
description: Draw an ESP-IDF project's five architecture diagrams by hand from its brief, into .espstack/architecture/draft/. Only for arch-init.
disable-model-invocation: true
---

# Diagrams

Draw each diagram as a Mermaid `flowchart`, in the order of the table. Each draft is the hand drawing that `arch-manifest` later matches.

| Diagram | Shows | Reads | Rules |
|---|---|---|---|
| `context-diagram` | The device as one box, the parties around it and what flows between them | `world.yaml` (`system`, `context`, `interfaces`), the scenarios in `brief.md` | `CTX-nn` |
| `hardware-block-diagram` | The processor and the devices it talks to directly, one line per bus, and no software | `hardware` in `world.yaml` | `HWB-nn` |
| `software-block-diagram` | Communication boxes, device aspects, drivers and the blocks above them, up to the product functions | the whole brief | `SWB-nn` |
| `organigram` | Who directs whom, from `main` down to the drivers | the brief, `draft/software-block-diagram.md` | `ORG-nn` |
| `layering-diagram` | The layers from the communication boxes up, each box joined to what it uses | the brief, the other drafts | `LAY-nn` |

## Rules

The rules are in `<plugin>/rules/rules.yaml`: area `diagrams` for all of them, and the area named after each diagram. The classes of each diagram are in `classes/<diagram>.yaml` next to this file, and the generator reads the same files.

## Steps

1. Read the brief, the diagram's rules and classes, and any draft of it. Never read the project's code.
2. Draw the diagram, then check it against each rule in turn and fix what breaks one. In pair mode, draw it with the mermaid-helper plugin's `mermaid-flowchart` skill.
3. Write `.espstack/architecture/draft/<diagram>.md`:

   ````markdown
   # <Diagram title>

   Drawn with the arch-diagrams skill, by its rules; not generated.

   ```mermaid
   <the source>
   ```
   ````

Write nothing else, except new questions in `brief/open-questions.md`.
