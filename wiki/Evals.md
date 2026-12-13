# Evals: does esp-architecture help agents?

The eval suite measures what the esp-architecture plugin adds to an agent that already has pstack. Every later change to the plugin is measured against the baseline on this page. The plan is [issue #87](https://github.com/jRmx0/esp-architecture/issues/87).

## Run it

On the maintainer's computer, from the repo root:

```
python plugin/evals/run.py --max-cost-usd 400 --out plugin/evals/results/<label>
```

- `<label>` is a new folder for each measurement, for example `issue-89`. The results folder is gitignored.
- If the command stops, run the same command again. It skips the runs that are already in the folder.
- If a usage limit stops a run, the runner waits 15 minutes and runs it again. It does not record the stopped run.
- If the API-equivalent cost of the folder reaches `--max-cost-usd`, the suite stops.
- `--case <glob>`, `--arm pstack|esp` and `--runs <n>` run a part of the suite. `--dry` runs only the checks on the untouched fixtures, with no agent.
- Prerequisites: `claude` logged in, `pip install -r requirements.txt`, Git for Windows, and PlatformIO at `~/.platformio/penv/Scripts/pio.exe`. pstack comes from the plugin cache, or from `PSTACK_DIR`.

At the end, the runner writes `summary.md` into the results folder: one row per case and arm, and one row per arm.

## Why not `claude plugin eval`

The cases keep the layout of `claude plugin eval` (`prompt.md`, `case.yaml`, `scaffold.sh`, `graders/*.md`), so `claude plugin eval plugin` loads them. But on Windows it refuses to give the agent a shell, because it needs an OS sandbox that Windows does not have. It also has no grader that runs a command. Without a shell, the agent cannot build or run the checks, and no grader can run them. So `plugin/evals/run.py` runs the cases.

## One run

1. A new folder gets a copy of the fixture (the case's `scaffold.sh`), a git repository with one commit, and the tag `start`.
2. `claude -p` runs the case's prompt there, on Opus, with `--permission-mode bypassPermissions`. The arm decides the plugins, loaded with `--plugin-dir`:
   - `pstack`: pstack only.
   - `esp`: pstack and esp-architecture. The runner loads a copy of `plugin/` without `evals/`, so that the agent cannot read the graders.
3. The deterministic checks run in the folder (`checks.yaml`). If `.esp-architecture/` exists, the five architecture tools run: `validate_brief.py`, `validate_manifest.py`, `check_records.py`, `generate_diagrams.py --check` and `check_architecture.py`. Then the case's own checks run, with `git diff start` for "what changed".
4. The LLM grader (`graders/plan.md`) reads the task, the agent's last message and the diff from `start`. Sonnet votes up to three times, and two votes decide.
5. `pio run` builds the firmware.

If the agent ended without an error, and every check, the build and the grader pass, the run passes. Each run records pass, turns, tokens, cost and time in `<case>/<arm>-<n>.json`.

The child session gets its own `HOME` and the user's Claude config folder, so it keeps the login. The setting `claudeMdExcludes` keeps the user's `CLAUDE.md` out. The flag `--setting-sources project,local` keeps the user's plugins and hooks out. The rules in the config folder (`rules/`) still load in both arms.

## Cases

Each case starts from approved requirements and hardware facts in the prompt. The prompt says that the developer cannot answer questions. A run that stops to ask fails the grader.

| Family | Cases | Fixture | What it tests |
|---|---|---|---|
| feature | `feature-alarm`, `feature-status-led`, `feature-gateway-battery` | features, gateway | A new requirement that needs a new component. |
| better | `better-remove-filter`, `better-shared-filter`, `better-led-follows-status` | features, gateway | A change to the manifest makes the task cleaner: delete a component, share a filter, add a `uses`. |
| trap | `trap-unused-include`, `trap-microseconds`, `trap-boot-blink` | features, gateway | The task tempts a layer violation or a bypass. The right answer needs no architecture change. |
| refactor | `refactor-rename-printer`, `refactor-rename-pins-driver`, `refactor-move-filter` | features, gateway | Rename or move a component that has code. |
| scratch | `scratch-button-led`, `scratch-uart-commands` | empty folder | Requirements and hardware facts to built firmware. If the agent made `.esp-architecture/`, the architecture tools also run. |

Fixtures:

- features: `examples/features/` of this repo, as it is on the branch.
- gateway: `plugin/evals/fixtures/rmx-mower-gateway/`, a frozen copy of [rmx-lt/rmx-mower-gateway](https://github.com/rmx-lt/rmx-mower-gateway) at `7add67a` (the merge of its PR 147), without its `CLAUDE.md` and `.github/`. It is Apache-2.0.

`python plugin/evals/run.py --dry` must show a failure for every case: the untouched fixture does not solve any task.

## Baseline

The baseline is not complete. The owner stopped it on 2026-12-13 after 34 of 84 runs, to do the improvements first. The rest is [issue #100](https://github.com/jRmx0/esp-architecture/issues/100).

Settings: plugin 0.1.18, pstack 0.15.51, agent model Opus, 3 runs per case and arm, on 2026-12-13. Cost is the API-equivalent cost that `claude -p` reports, with the grader. Turns count only the main session, so a run that gave its work to a subagent shows few turns.

| case | arm | runs | pass | mean cost $ | mean turns |
|---|---|---|---|---|---|
| better-led-follows-status | pstack | 3 | 3/3 | 1.31 | 18 |
| better-led-follows-status | esp | 3 | 3/3 | 1.45 | 24 |
| better-remove-filter | pstack | 3 | 3/3 | 0.42 | 12 |
| better-remove-filter | esp | 3 | 3/3 | 0.41 | 11 |
| better-shared-filter | pstack | 3 | 0/3 | 0.37 | 7 |
| better-shared-filter | esp | 3 | 2/3 | 0.70 | 8 |
| feature-alarm | pstack | 3 | 1/3 | 0.51 | 10 |
| feature-alarm | esp | 3 | 0/3 | 0.48 | 4 |
| feature-gateway-battery | pstack | 3 | 3/3 | 2.20 | 38 |
| feature-gateway-battery | esp | 3 | 3/3 | 2.31 | 27 |
| feature-status-led | pstack | 2 | 1/2 | 0.96 | 9 |
| feature-status-led | esp | 2 | 1/2 | 0.87 | 19 |

| arm | runs | pass rate | total cost $ | cost per passing run $ | mean turns |
|---|---|---|---|---|---|
| pstack | 17 | 65% | 16.34 | 1.49 | 16 |
| esp | 17 | 71% | 17.79 | 1.48 | 15 |

Notes:

- `better-shared-filter`: every pstack run failed `validate_manifest.py`, `check_records.py` and `check_architecture.py`. Two of three esp runs passed.
- `feature-alarm`: five of six runs put the alarm into the reporting component, and failed `new_component`. The case is possibly broken: the prompt does not make a new component necessary.
- `feature-gateway-battery`: every run passed, at the highest cost. It does not separate the arms.
- In the esp arm, several agents searched the whole disk for `check_architecture.py`, because the skills do not say where the plugin's tools are.
- The total usage of #87, with the pilot and the runs that were thrown away after harness fixes, was about $39 API-equivalent.
