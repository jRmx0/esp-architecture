# Workflow: architecture first, then code

How a project works with the espstack plugin. The skills, tools and checks are in [Home](Home.md).

## Architecture first

You write the architecture before the code. The code starts from an empty tree. Old code of the project, a tag or another project can be example code for the `arch-brief` skill. Example code saves questions. It is never truth and never a starting point for the new code.

## Red to green

The architecture works like a test in test-driven development. `check_architecture.py` reports a component without code as `missing`. A missing component is the red test: it shows the work that is left, and it does not fail CI. If a component has code that obeys the manifest, it is green.

A violation fails CI. The violations are `include`, `requires`, `folder`, `unowned`, `api`, `init`, `undeclared`, `absent`, `unused`, `verb`, `extern` and `main` ([Home](Home.md) §5). Missing means no `.c` file yet: the headers come first.

## The first architecture: orchestrator `init`

If the project has no `.espstack/architecture/`, the `orchestrator` skill picks `init`. The developer can also ask for `init`. It runs the skills in order, in one session: `arch-brief`, the five diagram skills, `arch-manifest`, then `arch-interfaces`.

The run is autonomous by default. The developer approves only the requirements and the hardware facts, in the `arch-brief` step. For each one that is missing, the agent gives options and a recommendation, and waits for the approval. Every other step is done when its check passes, and the agent commits it and goes on. The PR is the human review: the developer can read the generated diagrams there, but does not have to.

Pair mode is on request. The agent builds the architecture with the developer: each skill runs in its own worker session, the developer draws the drafts with the agent, and approves each step.

The diagram skills draw the drafts in `draft/` by their rules, and the `arch-manifest` skill writes the manifest until the diagrams it generates match the drafts. That comparison is the check of the first manifest.

The last step is a PR to `development` with only the architecture. Every declared header exists as a file (the `arch-interfaces` skill wrote it), and the PR adds the CI check. The PR has no `.c` file. The checker reports every component as missing, and CI passes. Without the headers it fails with `absent`.

## From the architecture to code: work packages

After the architecture PR, the `arch-work-packages` skill turns the plan into small parts. Each missing component is one work package. The tool `work_packages.py` lists them in build order: a package comes after every missing component it uses. So lower layers and core come first, and `main` comes last.

The skill opens one issue per package, with its folder, its headers, the components it uses and the requirements it serves. Then agents implement the packages one after another, each on its own branch and PR. With the pstack plugin, each package is one `/pstack:poteto-mode` task. The hooks and CI keep each package inside the plan. A package is done when the checker no longer reports its component as missing and the firmware builds.

If a package shows that the plan is wrong, the agent changes the manifest in the same PR, by the small change path below. After each merge, the skill runs the tool again and updates the issues to the new order. The order is derived from the manifest and is never stored.

## Changes to the architecture

The architecture can be wrong. A new feature or a better idea can show that it is wrong, and then you change it. The manifest holds the decision: there is no separate record.

After `init`, the manifest is the only source of the architecture. A change edits the manifest and generates the diagrams again. The generated diagrams in `diagrams/` are what a person reads. Nobody updates the drafts in `draft/` after `init`, and `compare_diagrams.py` does not run. The drafts stay as the hand drawings of the first architecture.

A change goes in the same PR as the code that needs it. The architecture commit comes before the code commits. CI fails on one without the other.

### Small change

A small change touches one or two components and adds no subsystem or layer. It does not use the orchestrator. The coding session does these steps:

1. Run the `arch-brief` skill if a requirement or a hardware fact changes. A new feature starts here, with its requirement in the brief. The feature in `features.yaml` cites the requirement ID. The code does not.
2. Run the `arch-manifest` skill. It edits the manifest and generates the diagrams again.
3. Run the `arch-interfaces` skill when a header changes.
4. Commit the architecture.
5. Commit the code, in the same PR.

The agent tells the developer which path it took. The developer can override it.

### Big change: orchestrator `modify`

If `.espstack/architecture/` exists, the `orchestrator` skill picks `modify`. It runs in one session:

1. It reads what changes from the request, and asks only for a requirement or a hardware fact that is not approved.
2. It runs the skills that the change touches (`arch-brief` when a requirement or a hardware fact changes, then `arch-manifest`, then `arch-interfaces` when a header changes) itself, one after another.
3. It runs all checks.
4. It ends with the architecture commit.

Then it tells the developer how the code follows. If the change only adds components, an architecture-only PR is enough, because CI passes with the new components missing. If the change moves or renames components that have code, one or more code sessions follow on the same branch. CI fails until the code follows.

## Sessions

Every skill can run in any session, one after another. A diagram skill that finds a gap in the brief runs the `arch-brief` skill in the same session. One worker session per skill is used only by orchestrator `init` in pair mode, or if the developer asks for it.

## The hooks

The plugin has two Claude Code hooks, in `plugin/hooks/`. They work only in a project with `.espstack/architecture/manifest/layers.yaml`. A missing component never triggers them.

- After the agent edits or writes a file in `main/` or `components/`, the hook runs `check_architecture.py`. If it finds a violation, the agent gets the report right after the edit.
- Before the agent ends its turn, the hook runs `check_architecture.py` and `generate_diagrams.py --check`. If either fails, the agent cannot end the turn and gets the report.

The hook before the end of the turn has two limits:

- It blocks once. The agent continues with the report. If the agent tries to end the turn again, the hook lets it, because some problems need the developer. An example is diagrams that a different plugin version generated.
- It runs only if `git status` shows changes (staged, unstaged or untracked) under `main/`, `components/` or `.espstack/architecture/`. A session that changed none of them is not blocked. Outside a git repository, it always runs.

The hooks run the tools of the installed plugin with `python`, which must have the packages of `requirements.txt`.

To turn the hooks off for one session, start Claude Code with the environment variable `ESPSTACK_HOOKS=off`, for example `ESPSTACK_HOOKS=off claude`. CI still runs the checks. If a project settings file in `.claude/` turns the hooks off, the checker reports it as `hooks S`.

## The CI check

The plugin ships a GitHub Actions workflow, `plugin/templates/espstack.yml`. It runs the checks in CI on every pull request and on pushes to `development` and `main`:

1. `validate_brief.py`: the brief is well formed.
2. `validate_manifest.py`: the manifest is valid.
3. `check_records.py`: every functional requirement is in a feature or core group, and every requirement ID in the manifest exists.
4. `generate_diagrams.py --check`: the generated diagrams are up to date.
5. `check_architecture.py`: the code obeys the manifest. Missing components pass, violations fail.

The workflow gets the tools from the `development` branch of this repo, so it always runs the newest checks. The plugin has no releases. The workflow does not use the plugin that is installed on the developer's computer. The checker's report (the missing components and the progress line) shows in the job summary.

To add the check to a project:

1. Copy `plugin/templates/espstack.yml` to `.github/workflows/espstack.yml` in the project.
2. If the project's branches are not `development` and `main`, change `branches`.
3. Add the workflow in the first architecture-only PR. CI passes, because every component is missing.
4. After the merge, make the job `architecture` a required status check in the branch protection rules of the default branch.

If a newer checker finds violations, fix them in the next PR. A project that copied an older template pins `ref` to a release tag. Copy the template again, once.

The checker compares the workflow with the template of its own version (`ci W`). If the project has `.github/workflows/`, the workflow must exist, run on `pull_request`, and have the template's job `architecture`, with `ref: development`. Only `runs-on` and the branches may differ. GitHub's branch protection is not in the repository, so the checker cannot see if the job is a required check.

## Moving a project from esp-architecture

The plugin was called esp-architecture before it became espstack. A project that used it makes these changes once, in one PR:

1. Move the folder `.esp-architecture/` to `.espstack/architecture/` with `git mv`.
2. Delete `.github/workflows/esp-architecture.yml`, then copy `plugin/templates/espstack.yml` to `.github/workflows/espstack.yml`.
3. If the project settings set `ESP_ARCHITECTURE_HOOKS`, rename it to `ESPSTACK_HOOKS`.
4. Make the job `architecture` of the new workflow the required check again.
