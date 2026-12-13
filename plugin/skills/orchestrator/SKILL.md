---
name: orchestrator
description: Guide an ESP-IDF project's architecture with the esp-architecture skills (brief, the five diagram skills, manifest, interfaces) in one of two modes. Mode init builds the first architecture, with one worker session per skill. Mode modify makes a big change to an existing architecture in this session. Use when the developer wants to run the whole esp-architecture flow or asks what the next step is. Also use for a big architecture change, such as a new subsystem or layer, or more than two components.
---

# Orchestrator

Runs the esp-architecture skills in order. The architecture comes first and the code follows it, like a test that is red until the code makes it green. The workflow is in the plugin repository's `wiki/Workflow.md`.

## Pick the mode

| Mode | Pick it when |
|---|---|
| `init` | The project has no `.esp-architecture/`, or the developer asks for `init`. It builds the first architecture. |
| `modify` | `.esp-architecture/` exists. It makes a big change to it. |

Before you start, tell the developer which mode you picked and why. A small change (one or two components, no new subsystem or layer) does not use the orchestrator. For a small change, the coding session runs the affected skills itself, as `wiki/Workflow.md` says.

## Boundaries

- In `init`, the orchestrator does none of the skills' work. It never writes under `.esp-architecture/`, never answers an open question, never draws. A gap goes back to the skill that owns it.
- In `modify`, the orchestrator runs the skills itself in this session, one after another, each by its own rules.
- Run one skill at a time, in this checkout, on this branch. Each skill can add to `brief/open-questions.md`, and later skills read earlier results. So skills never run in parallel and never switch branches.
- The developer decides that a step is done. There are no other approval gates.
- Approval alone means: go on with whatever is left. If the developer asks for a commit (for example "Approved, commit"), commit. Otherwise, leave the work uncommitted.

## The steps

| # | Skill | Done when |
|---|---|---|
| 1 | `brief` | `python <plugin>/tools/validate_brief.py --project .` exits 0, the developer approved |
| 2 | `context-diagram` | `draft/context-diagram.md` written, the developer approved |
| 3 | `hardware-block-diagram` | `draft/hardware-block-diagram.md` written, the developer approved |
| 4 | `software-block-diagram` | `draft/software-block-diagram.md` written, the developer approved |
| 5 | `organigram` | `draft/organigram.md` written, the developer approved |
| 6 | `layering-diagram` | `draft/layering-diagram.md` written, the developer approved |
| 7 | `manifest` | the four checks in step 3 of the manifest skill's init steps pass (`compare_diagrams.py --project .` reports no difference), the developer approved |
| 8 | `interfaces` | every declared header exists, and `python <plugin>/tools/check_architecture.py --project .` exits 0 with only missing components, the developer approved |

Before any step after the brief, read `.esp-architecture/brief/open-questions.md`. If it has a question, the next step is `brief`, to answer it. If a question's `Blocks` names an earlier drawing, that drawing's skill runs again after the brief.

## `init`

### Where to start

Read `.esp-architecture/` and pick the first step that is not done. Before you start anything, tell the developer where the project stands and what comes next.

### Starting a worker

If the host can start a session that the developer can open, start one per step. An example is the session tool of the Claude desktop app. Start it in this project's folder, without a separate worktree. Give it this brief, in a few lines:

- Run the `esp-architecture:<skill>` skill on the project at `<project root>`.
- Stay on branch `<branch>`. If the developer approves and asks for a commit, commit. Push nothing.
- For `brief`: the example code is the code that the developer points to. Answer every open question.
- Done when: the row's "Done when" above. If the developer is satisfied, stop.

Then tell the developer that the worker is up and to open it. Start nothing else while it runs. If the host cannot start sessions, tell the developer the exact skill to run, and wait for them to come back.

### Checking a worker

When a worker ends, or the developer comes back:

1. Read `git status` and `git log`. Make sure that the step's files are there and that nothing outside its boundaries changed. Say what is committed and what is not.
2. Run the step's check from the table.
3. Read `open-questions.md`.
4. Tell the developer in a few lines what the step left and what comes next. If the check fails, say what failed. Then start the same skill again with that failure as its brief.

### The last step

After step 8 passes with no open questions, run `python <plugin>/tools/check_architecture.py --project .`. It reports every component as missing and exits 0, because every declared header exists and no `.c` file does. Before step 8 it fails with an `absent` finding for each header still to write. Offer a PR to `development` with the architecture and the headers: `.esp-architecture/`, the header files in the api and component folders, and the CI check. The PR has no `.c` file.

## `modify`

1. Ask the developer what changes.
2. Find the skills that the change touches: always `manifest`. Add `brief` for a changed requirement or hardware fact. The diagram skills do not run: after `init`, the manifest is the only source, and nobody updates the drafts.
3. Run them in this session, one after another, in the order of the table. Follow each skill's own rules. Run `interfaces` after `manifest` when a header is added, moved or removed.
4. Run all checks: `validate_brief.py`, the three checks of the manifest skill's change mode, and `check_architecture.py --project .`.
5. If the developer asks for a commit, commit the architecture in one commit.
6. Tell the developer how the code follows:
   - If the change only adds components, open an architecture-only PR. CI passes with the new components missing.
   - If the change moves or renames components that have code, the code follows on the same branch, in one or more code sessions. CI fails until the code follows.
