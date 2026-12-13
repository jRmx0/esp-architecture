---
name: orchestrator
description: Guide an ESP-IDF project's architecture with the espstack skills (brief, the five diagram skills, manifest, interfaces) in one of two modes. Mode init builds the first architecture in this session, autonomous by default, with worker sessions only in pair mode. Mode modify makes a big change to an existing architecture in this session. Use when the developer wants to run the whole espstack flow or asks what the next step is. Also use for a big architecture change, such as a new subsystem or layer, or more than two components.
---

# Orchestrator

Runs the espstack skills in order. The architecture comes first and the code follows it, like a test that is red until the code makes it green. The workflow is in the plugin repository's `wiki/Workflow.md`.

## Pick the mode

| Mode | Pick it when |
|---|---|
| `init` | The project has no `.espstack/architecture/`, or the developer asks for `init`. It builds the first architecture. |
| `modify` | `.espstack/architecture/` exists. It makes a big change to it. |

Both modes are autonomous by default: a step is done when its check passes, and the PR is the human review. The developer approves only the requirements and the hardware facts, in the `arch-brief` step. Pair mode, on request: the developer approves each step, as the skills' pair mode says.

Before you start, tell the developer which mode you picked and why. A small change (one or two components, no new subsystem or layer) does not use the orchestrator. For a small change, the coding session runs the affected skills itself, as `wiki/Workflow.md` says.

## Boundaries

- The orchestrator runs the skills itself in this session, one after another, each by its own rules. Only `init` in pair mode starts a worker session per skill; then the orchestrator does none of the skills' work, never writes under `.espstack/architecture/`, never answers an open question and never draws. A gap goes back to the skill that owns it.
- Run one skill at a time, in this checkout, on this branch. Each skill can add to `brief/open-questions.md`, and later skills read earlier results. So skills never run in parallel and never switch branches.
- Autonomous: a step is done when its check passes. Commit it, and go on with the next step without a stop. The only stop is a requirement or a hardware fact that the developer has not approved.
- Pair mode: the developer decides that a step is done. Approval alone means: go on with whatever is left. If the developer asks for a commit (for example "Approved, commit"), commit. Otherwise, leave the work uncommitted.

## The steps

| # | Skill | Done when |
|---|---|---|
| 1 | `arch-brief` | `python <plugin>/tools/validate_brief.py --project .` exits 0, and the developer approved every requirement and hardware fact |
| 2 | `context-diagram` | `draft/context-diagram.md` written |
| 3 | `hardware-block-diagram` | `draft/hardware-block-diagram.md` written |
| 4 | `software-block-diagram` | `draft/software-block-diagram.md` written |
| 5 | `organigram` | `draft/organigram.md` written |
| 6 | `layering-diagram` | `draft/layering-diagram.md` written |
| 7 | `arch-manifest` | the four checks in step 3 of the arch-manifest skill's init steps pass (`compare_diagrams.py --project .` reports no difference) |
| 8 | `arch-interfaces` | every declared header exists, and `python <plugin>/tools/check_architecture.py --project .` exits 0 with only missing components |

Before any step after the brief, read `.espstack/architecture/brief/open-questions.md`. If it has a question, the next step is `arch-brief`, to answer it. If a question's `Blocks` names an earlier drawing, that drawing's skill runs again after the brief. In pair mode, each step's "Done when" also needs the developer's approval.

## `init`

### Where to start

Read `.espstack/architecture/` and pick the first step that is not done. Before you start anything, tell the developer where the project stands and what comes next.

### Autonomous (the default)

Run the steps from the table in this session, in order. After each step:

1. Run the step's check from the table. If it fails, fix the cause by the skill's rules and run it again.
2. Read `open-questions.md`, and answer each question as the note under the table says.
3. Commit the step, one commit per step.

Then go on with the next step. Do not stop to report between steps.

### Pair mode: starting a worker

If the host can start a session that the developer can open, start one per step. An example is the session tool of the Claude desktop app. Start it in this project's folder, without a separate worktree. Give it this brief, in a few lines:

- Run the `espstack:<skill>` skill on the project at `<project root>`.
- Stay on branch `<branch>`. If the developer approves and asks for a commit, commit. Push nothing.
- For `arch-brief`: the example code is the code that the developer points to. Answer every open question.
- Done when: the row's "Done when" above. If the developer is satisfied, stop.

Then tell the developer that the worker is up and to open it. Start nothing else while it runs. If the host cannot start sessions, tell the developer the exact skill to run, and wait for them to come back.

### Pair mode: checking a worker

When a worker ends, or the developer comes back:

1. Read `git status` and `git log`. Make sure that the step's files are there and that nothing outside its boundaries changed. Say what is committed and what is not.
2. Run the step's check from the table.
3. Read `open-questions.md`.
4. Tell the developer in a few lines what the step left and what comes next. If the check fails, say what failed. Then start the same skill again with that failure as its brief.

### The last step

After step 8 passes with no open questions, run `python <plugin>/tools/check_architecture.py --project .`. It reports every component as missing and exits 0, because every declared header exists and no `.c` file does. Before step 8 it fails with an `absent` finding for each header still to write. Open a PR to `development` with the architecture and the headers (in pair mode, offer it): `.espstack/architecture/`, the header files in the api and component folders, and the CI check. The PR has no `.c` file.

The code comes next, in the `arch-work-packages` skill: one issue, branch and PR per missing component, in build order.

## `modify`

1. Read what changes from the request. Ask the developer only for a requirement or a hardware fact that is not approved.
2. Find the skills that the change touches: always `arch-manifest`. Add `arch-brief` for a changed requirement or hardware fact. The diagram skills do not run: after `init`, the manifest is the only source, and nobody updates the drafts.
3. Run them in this session, one after another, in the order of the table. Follow each skill's own rules. Run `arch-interfaces` after `arch-manifest` when a header is added, moved or removed.
4. Run all checks: `validate_brief.py`, the three checks of the arch-manifest skill's change mode, and `check_architecture.py --project .`.
5. Commit the architecture in one commit. In pair mode, commit only when the developer asks for it.
6. Tell the developer how the code follows:
   - If the change only adds components, open an architecture-only PR. CI passes with the new components missing.
   - If the change moves or renames components that have code, the code follows on the same branch, in one or more code sessions. CI fails until the code follows.
