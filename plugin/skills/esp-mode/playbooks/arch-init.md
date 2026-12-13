# Arch init

The first architecture of a project with no `.espstack/architecture/`. Start at the first step that is not done, and tell the developer where the project stands.

| # | Skill | Done when |
|---|---|---|
| 1 | `arch-brief` | `python <plugin>/tools/validate_brief.py --project .` exits 0, and the developer approved every requirement and hardware fact |
| 2 | `arch-diagrams` | the five drafts are in `.espstack/architecture/draft/` |
| 3 | `arch-manifest` | its init checks pass, and `compare_diagrams.py --project .` reports no difference |
| 4 | `arch-interfaces` | every declared header exists, and `python <plugin>/tools/check_architecture.py --project .` exits 0 with only missing components |

After each step:

1. Run its check. If it fails, fix the cause by the skill's rules and run it again.
2. Read `brief/open-questions.md`. A question sends you to `arch-brief`. If its `Blocks` names a drawn draft, draw that draft again after the brief.
3. Commit the step, one commit per step.

After step 4, with no open question, open a PR to `development` with `.espstack/architecture/`, the headers and the CI check from `<plugin>/templates/espstack.yml`. The PR has no `.c` file: CI passes because every component is missing. The code comes next, in `arch-work-packages`.
