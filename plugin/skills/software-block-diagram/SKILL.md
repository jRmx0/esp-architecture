---
name: software-block-diagram
description: Draw an ESP-IDF project's software block diagram by hand, from its brief, by this skill's rules. Use when the developer asks for the software block diagram, which blocks the firmware has, or what owns what. Saves the approved drawing to .esp-architecture/draft/software-block-diagram.md.
---

# Software block diagram

Draws the pieces of software from the hardware up to the product functions: communication boxes, drivers and the blocks above them. The drawing is made by hand with the developer, one change at a time, and saved to `.esp-architecture/draft/software-block-diagram.md`. The manifest skill later writes the manifest from the drafts and checks the generated diagrams against them. This skill is for the first architecture (orchestrator `init`) only. After `init`, the manifest is the only source: a change goes to the manifest skill, and the current diagram is the generated `.esp-architecture/diagrams/software-block-diagram.md`.

## Boundaries

- **Read only the brief** (`.esp-architecture/brief/`): all of the brief: `world.yaml` for the hardware and interfaces, `brief.md` and `requirements.md` for the product functions. Never the project's code, and never ask the developer about the product: that is the brief skill's job.
- **Missing information becomes an open question.** When the brief does not say what a box or line needs, add it to `.esp-architecture/brief/open-questions.md`:

  ```markdown
  ## <the question>
  - Asked by: software-block-diagram
  - Blocks: <what cannot be drawn without it>
  ```

  Draw the rest, then run the brief skill in this session to answer it, and come back to the drawing. Never invent a fact.
- **Write only** `.esp-architecture/draft/software-block-diagram.md` and new questions in `.esp-architecture/brief/open-questions.md`.

## Rules

[rules.md](rules.md) holds this diagram's rules, each with an ID. Follow all of them; name the rule's ID when you explain a choice. Style boxes only through the classes in [classes.yaml](classes.yaml): each class is one Mermaid `classDef`. A kind of box with no class gets a new class there, in a plugin change, never an inline style. The one exception is the badge markup of shared blocks (SWB-15).

## Steps

1. Read the brief, the rules and the classes, and `draft/software-block-diagram.md` if a drawing exists.
2. Draw with the mermaid-helper plugin (its `mermaid-flowchart` skill): a Mermaid `flowchart`, saved as a draft the developer opens in the browser.
3. Change it one point at a time with the developer, reading their notes on the draft, until they are satisfied. When a rule does not fit, say so and agree the change with the developer; a rule change is a plugin change.
4. Copy the final source from the mermaid-helper draft into `.esp-architecture/draft/software-block-diagram.md` (the drafts live outside the repository):

   ````markdown
   # Software block diagram

   Hand-drawn with the software-block-diagram skill, by its rules; not generated.

   ```mermaid
   <the source>
   ```
   ````

5. When the developer approves, go on with whatever is left. Commit the draft only when they ask for it (for example "Approved, commit").
