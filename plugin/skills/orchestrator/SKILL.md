---
name: orchestrator
description: Guide an ESP-IDF project from what it builds to architecture as code from one session, starting each esp-architecture skill (brief, the five diagram skills, manifest) as its own worker session and checking what it left before the next. Use when the developer wants to run the whole esp-architecture flow, asks what the next step is, or wants to rebuild a project's .esp-architecture/ from an older one.
---

# Orchestrator

Runs the esp-architecture skills in order from one session. Each step is a worker session the developer opens and talks to, because every skill is a conversation with them: questions, drawing notes, their OK. The orchestrator works out the next step, starts it, checks the result when the worker is done, and moves on.

## Boundaries

- **The orchestrator does none of the skills' work.** It never writes under `.esp-architecture/` (the archive move below is the one exception), never answers an open question, never draws. A gap goes back to the skill that owns it.
- **One worker at a time, in this checkout, on this branch.** Each may add to `brief/open-questions.md` and later skills read earlier results, so workers never run in parallel and never switch branches.
- **The developer decides when a step is done.** A worker ends when the developer is satisfied; the orchestrator then checks it and says what it found. No approval gates beyond that.
- **Commit only when asked.** This holds for every worker and for the orchestrator's own archive move: approval alone means go on with whatever is left. Commit only when they ask for it (for example "Approved, commit"); without that, leave the work uncommitted.

## The steps

| # | Skill | Done when |
|---|---|---|
| 1 | `brief` | `python <plugin>/tools/validate_brief.py --project .` exits 0, the developer approved |
| 2 | `context-diagram` | `draft/context-diagram.md` written, the developer approved |
| 3 | `hardware-block-diagram` | `draft/hardware-block-diagram.md` written, the developer approved |
| 4 | `software-block-diagram` | `draft/software-block-diagram.md` written, the developer approved |
| 5 | `organigram` | `draft/organigram.md` written, the developer approved |
| 6 | `layering-diagram` | `draft/layering-diagram.md` written, the developer approved |
| 7 | `manifest` | the four checks in the manifest skill's step 3 pass (`compare_diagrams.py --project .` reports no difference), the developer approved |

**Open questions first.** Before starting any step after the brief, read `.esp-architecture/brief/open-questions.md`. If it has a question, the next worker is `brief`, to answer them; then go on. A question whose `Blocks` names an earlier drawing means that drawing's skill runs again after the brief.

**Where to start.** Read `.esp-architecture/` and pick the first step not done. Tell the developer where the project stands and what comes next before starting anything.

## An older `.esp-architecture/`

When `.esp-architecture/` exists but has no `brief/` (an older layout: `decisions/`, `requirements/`, a manifest written without the skills), the project is rebuilt from it:

1. With the developer's OK, move it: `git mv .esp-architecture .esp-architecture-archive`. When they ask to commit, commit the move on its own, message "Archive .esp-architecture to rebuild it with the skills".
2. Tell the brief worker the archive is example code: a shortcut that saves questions, never truth. No other worker reads it.
3. When step 7 is done, offer to delete the archive; commit the deletion on its own when asked.

## Starting a worker

If the host can start another session the developer can open (for example the Claude desktop app's session tool), start one per step, in this project's folder, without a separate worktree. Its brief, in a few lines:

- Run the `esp-architecture:<skill>` skill on the project at `<project root>`.
- Stay on branch `<branch>`; commit only when the developer approves and asks for it (for example "Approved, commit"); push nothing.
- For `brief`: the example code is `<the project's code>` (and `.esp-architecture-archive/` when there is one); answer every open question.
- Done when: the row's "Done when" above. Stop when the developer is satisfied.

Then tell the developer the worker is up and to open it. Start nothing else while it runs.

If the host cannot start sessions, tell the developer the exact skill to run in a new session, and wait for them to come back.

## Checking a worker

When a worker ends, or the developer comes back:

1. Read `git status` and `git log`: the step's files are there, nothing outside its boundaries changed. Say what is committed and what is not.
2. Run the step's check from the table.
3. Read `open-questions.md`.
4. Tell the developer in a few lines what the step left and what comes next. If the check fails, say what failed and start the same skill again with that as its brief.

The flow is done when step 7 passes with no open questions. Then the project's CI can keep the diagrams in step with `generate_diagrams.py --check`.
