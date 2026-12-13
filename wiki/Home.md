# esp-architecture: architecture as code for ESP-IDF projects

What the [esp-architecture](https://github.com/jRmx0/esp-architecture) plugin is and how it is used. The plan and open work are in [epic #1](https://github.com/jRmx0/esp-architecture/issues/1). How a project works with it, architecture first and then code, is in [Workflow](Workflow.md). How the plugin is measured is in [Evals](Evals.md).

## 1. Purpose

AI agents that write ESP-IDF firmware tend to ignore architecture. The plugin makes the architecture a file the build and a checker enforce, so a violation blocks the agent instead of being a review comment.

## 2. Current state

The plugin installs in Claude Code. Its skills (§9) take a project from what it builds to architecture as code, and its hooks run the checks while an agent codes ([Workflow](Workflow.md)). It ships the manifest schema and its validator (§4), the checker that compares the code with the manifest (§5), the diagram generator (§6), the requirements check (§7), the rule catalog (§8) and a CI workflow that runs the checks ([Workflow](Workflow.md)). The open work is in the epic's sub-issues.

## 3. Rule sources

Rules are public, in our own words, each with an ID and a rationale. Where a rule comes from (book, page, context) is kept only in each maintainer's local `sources.local.yaml`, which git ignores, so no copyrighted text or citation is published. Espressif documentation is cited openly. The rules are in `plugin/rules/rules.yaml` (§8). Before a PR that touches them, a maintainer runs `python tools/check_sources.py`: it fails when a rule has no entry (source, location, context) in `sources.local.yaml` or an entry names no rule, and it skips when the file is absent, as in CI.

## 4. The manifest: `.esp-architecture/manifest/`

A project keeps its architecture in `.esp-architecture/`, which holds only folders, one per kind of file:

| Folder | Holds | Written by |
|---|---|---|
| `brief/` | what the project builds: `brief.md`, `world.yaml`, `requirements.md` (§7), `open-questions.md` (§9) | the `brief` skill |
| `draft/` | hand-written content before it is formalized: the hand-drawn diagrams, `<skill>.md` (§9.2). Used only in `init` | the diagram skills |
| `manifest/` | `layers.yaml`, `subsystems.yaml`, `features.yaml`, `aspects.yaml`, `concurrency.yaml`, `components/<id>.yaml` (this section) | the `manifest` skill |
| `diagrams/` | `<diagram>.md`, one per diagram skill (§6) | `generate_diagrams.py` |

A folder of small files describes the design, one schema per kind of file; what the project builds (system, context, hardware, interfaces) is in the brief's `world.yaml` (§9.1), and the manifest refers to its ids. The validator, the checker and the diagram generator read both. Every file has `version: 1`. `plugin/tools/load_manifest.py` loads the folder and joins the files for the validator, the checker, the diagram generator, the requirements check and the hooks. Schemas: `plugin/schema/<kind>.schema.json` (editors with the YAML language server pick one up from a `# yaml-language-server: $schema=...` first line). Example: `examples/gateway/world.yaml` and `examples/gateway/manifest/`, transcribed from rmx-mower-gateway; not a reviewed design.

| File | Holds | Feeds |
|---|---|---|
| `aspects.yaml` | Per device and bus of the brief, the `names` of what the firmware stores, exchanges, switches or senses there, with a `title` when more than one | Software block diagram |
| `subsystems.yaml` | Mandatory, at least one: the blocks of the software block diagram, each an `id`, `class` (from the software block diagram skill's `classes.yaml`) and, for a shared block (`shared_N` class, SWB-15), its `badge` letter and `description`. A subsystem with several components is a container of them; with one it is one box | Software block diagram |
| `features.yaml` | `features` and `core`, the grouping of the code (§4.1). Each entry: `id`, `description`, `requirements` (at least one; a requirement in at most one entry) and `api: [{header, includes, implemented_by}]` | Folders, scope of headers, checker |
| `layers.yaml` | `layers`, ordered from the top (application) to the bottom (platform), each with an optional `drivers: true` (at most one layer; the layer of the drivers); and `allow_sideways` | Layering diagram, validator |
| `components/<id>.yaml` | One component; the file name is its `id`. `subsystem` (mandatory, a declared subsystem), `feature` (a feature or core group of `features.yaml`; required for every component except `main`), optional `lines` (contents shown as lines in its box), layer, `interfaces` (its public headers, each `{header, includes}`; `includes` lists headers of the same component), `uses` (headers of other components it includes), `idf_requires` (ESP-IDF or managed components), `hardware` (buses or devices of the brief), `requirements` (`F-REQ-nnn` or `NF-REQ-nnn`) | `uses` gives the component's edges: the organigram and the lines of the block and layering diagrams |
| `concurrency.yaml` | `tasks`, `isrs`: owner component, priority, stack, source (optional file) | Task table under the organigram, the checker |

Validate:

```
pip install -r requirements.txt
python plugin/tools/validate_manifest.py .esp-architecture/manifest [--world .esp-architecture/brief/world.yaml]
```

Exit 0 when valid, 1 with one error per line. Besides each file's schema it checks:

- a component's file name is its `id`; no other file is in the folder
- every `id` is snake_case (words joined by single underscores); diagrams show it with spaces, and there is no `name` field
- header names are unique in the project; a component's header is `<id>.h` or `<id>_<role>.h`
- `includes` name headers of the same component; every `uses` names a declared header, and a component does not use its own
- every declared header has a user: a `uses`, or an `includes` of another header of the same component (for an api header, a user other than its implementer)
- a component interface is in the `uses` only of components of the same feature or core group; from outside, and from `main`, only api headers are used
- `features.yaml`: ids are unique across features and core; every entry has requirements, and a requirement is in one entry only; `implemented_by` is a component of the same entry; api header names follow the entry (`<id>.h` or `<id>_<role>.h`); every component except `main` names a declared entry; core uses no feature; no cycle between entries (edges come from `uses`)
- every id is unique across subsystems, layers, components and the brief's actors, buses, devices and interfaces; `system` is reserved
- every reference exists: a component's subsystem, layer, `hardware` (in the brief); an aspect's device and that device's bus; a subsystem's class; a task's or ISR's component
- dependencies go down or sideways, never up; sideways only with `allow_sideways`
- no dependency cycles
- every subsystem has at least one component

Tests: `python -m unittest discover -s tests`.

### 4.1 Features, core and folders

The code is grouped into features (the product's parts) and core groups (code that several features use), both listed in `features.yaml` with their requirements. A feature may use core and other features, core may use only core, and no cycle is allowed. Subsystems keep their own meaning (ownership, organigram). Folders are derived from the manifest, so they cannot drift from it:

```
main/                                                        main (app_main, start order)
components/features/<feature>/<feature>_api/include/*.h      the header-only api component
components/features/<feature>/impl/<id>/                     a component of the feature
components/core/<group>/<group>_api/, components/core/<group>/impl/<id>/    the same for a core group
```

A header is either an api header (declared in `features.yaml`, defined by one `implemented_by` component, usable by everyone) or a component interface (declared in the component's file, usable only inside its feature or core group). An edge to an api header lands on the component that implements it. Build wiring, proved with `idf.py` (ESP-IDF v6.1) and PlatformIO (`espressif32@7.1.0`) on `examples/features/`:

```cmake
cmake_minimum_required(VERSION 3.16)

# esp-architecture: search the folder of every feature and core group, and its impl/ folder, for components.
file(GLOB architecture_dirs LIST_DIRECTORIES true
     "${CMAKE_CURRENT_LIST_DIR}/components/features/*"
     "${CMAKE_CURRENT_LIST_DIR}/components/core/*"
     "${CMAKE_CURRENT_LIST_DIR}/components/features/*/impl"
     "${CMAKE_CURRENT_LIST_DIR}/components/core/*/impl")
set(EXTRA_COMPONENT_DIRS ${architecture_dirs})

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
idf_build_set_property(MINIMAL_BUILD ON)   # build only what main requires, followed transitively
project(my_project)
```

`main/CMakeLists.txt` requires the api component of every api it includes and, for linking only, every component that implements an api. A component requires only the api components it includes, never the component behind an api. With `MINIMAL_BUILD` on, a component that no REQUIRES reaches is not built, so main must name the implementers: a build without them fails at link time. PlatformIO needs `src_dir = main` in `platformio.ini` (`[platformio]` section) and builds the same project. `examples/features/` is a working project.

### 4.2 Interface rules

The interfaces are the real header files, written before the code by the `interfaces` skill (§9). The manifest declares them (§4); the checker enforces them (§5).

- Two levels: the api headers of a feature or core group (in its header-only `<entry>_api` component) and the interface headers of a component. Only declared headers are public; private headers and `.c` files are not declared.
- A header is named `<id>.h` or `<id>_<role>.h` (an api header: `<entry>.h` or `<entry>_<role>.h`), unique in the project; a function is `<header without .h>_<verb>`.
- Full use: a user calls every function its headers declare, including those of the headers they include. A header nobody uses fails, so does a declared header with no file (`absent`) and a header in an `include/` folder that is not declared (`undeclared`).
- Every api header has `<header>_init`, safe to call twice.
- On the layer marked `drivers: true`, a component's interface has only `open`, `close`, `read`, `write` and `ioctl_<action>` functions. `close` is in its own header `<id>_close.h`, which holds only `<id>_close` and is included only by the component that recovers it; recovery is close then open.
- A public header declares no non-const `extern` variable.

## 5. The checker

```
python plugin/tools/check_architecture.py --project <project root>
```

The architecture comes first, like a failing test: the manifest is written before the code. Code that breaks the architecture fails the check. A component without a `.c` file is missing, which is progress, not a failure. No violation is ever accepted ([Workflow](Workflow.md)).

The checker reads the manifest folder `.esp-architecture/manifest/` and validates it with the brief's `world.yaml` (`--world`, default `../brief/world.yaml` next to the manifest's folder), as `validate_manifest.py` does. Then it reads the project's ESP-IDF component directories, those with a `CMakeLists.txt` in the derived places (§4.1). Each finding has a stable key:

| Key | Meaning |
|---|---|
| `include A -> B` | A file of component A includes a header of component B that A does not list in `uses`; this catches a private header of B and a header of another feature's component. The detail says `(upward)` when B is in a higher layer. One key per pair of components, not per file. |
| `requires D -> R` | ESP-IDF component directory D requires R (`REQUIRES`, `PRIV_REQUIRES` or an `idf_component.yml` dependency), and no component in D allows it. A component may require its `idf_requires`, the api component of each api header it uses, and the components whose interface it uses. `main` may also require every component that implements an api, to link it (§4.1). |
| `folder D` | D is an ESP-IDF component directory that is the folder of no component and no api (a component in the wrong folder). |
| `unowned F` | Source file F is in a component or api folder but belongs to no component; an api folder holds only the headers of its api. |
| `outside F` | Source file F is under `components/` but in no component's or api's folder, for example in a feature's folder itself or in a folder with no `CMakeLists.txt`. A file in a `folder D` is not reported again. |
| `api H F` | Function F of api header H has no definition in the component that implements H (a regex finds the prototypes; macros and function pointers can fool it). |
| `init H` | Api header H declares no `<H without .h>_init` function. |
| `undeclared H` | Header H is in the `include/` folder of a component or an api, and the manifest does not declare it (`interfaces` or `api`). |
| `absent H` | The manifest declares header H (component interface or api), and no file of that name exists in the component's or the api's folder. Headers come before code, so the header must exist even when no `.c` file does. |
| `unused A -> f` | A lists a header in `uses`, but its `.c` files never name function f, which that header or a header it includes declares (full use). Comments do not count. |
| `verb H f` | Function f of header H does not start with `<H without .h>_`; on the component interface of a component in the layer marked `drivers: true` it must also be `open`, `close`, `read`, `write` or `ioctl_<action>` after the prefix; the header `<id>_close.h` of such a component holds only `<id>_close`. Api headers are not bound to the verbs. |
| `extern H v` | Header H declares the non-const `extern` variable v. |
| `ci W` | The project has `.github/workflows/` but not the template's checks in W, `.github/workflows/esp-architecture.yml`: the file is absent, it does not run on `pull_request`, its plugin `ref` is older than the template's, or its job `architecture` differs from the template's in any other way. Only `runs-on` may differ, and `ref` may name a newer release. Branches are not checked. |
| `hooks S` | The project's Claude Code settings file S (`.claude/settings.json` or `.claude/settings.local.json`) turns the hooks off: `disableAllHooks: true`, or `ESP_ARCHITECTURE_HOOKS` set to `off` in its `env`. |
| `missing C` | Component C has no `.c` file in its folder yet. Not a violation. |

The report has one line per violation, the list of missing components and a progress line, for example `4 of 12 components have code, 0 violations`. Exit 0 when the only findings are `missing`, 1 on any other finding or an invalid manifest, 2 on bad usage.

Includes are matched by header file name against the files components own; headers no component owns (ESP-IDF, libc) are skipped, and the build enforces those once each component is its own ESP-IDF component.

Why it reads `CMakeLists.txt` and not the build's `project_description.json`: the description is only as current as the last build. PlatformIO writes it to `.pio/build/<env>/project_description.json`; in rmx-mower-gateway both that copy and `build/project_description.json` predated the last `main/CMakeLists.txt` change (checked 2026-11-22). Limits: literal names only (no `${VAR}`, no `if()`), and `EXTRA_COMPONENT_DIRS` is not read.

### 5.1 First run on rmx-mower-gateway (2026-11-22)

Code at `725a2ce`, manifest `examples/gateway/manifest/` (then one file, `architecture.yaml`), an example transcribed from the as-built code with two fixes (the code's upward `cell -> usage` is not in it; `supervisor -> ntrip` is added), not a reviewed target; the pilot's design will replace it. 78 violations:

- 16 `shared`: every module except `rmx_codec` lives in `main`.
- 47 `include` pairs, 6 upward: `cell` → `gwstate`, `metrics`, `usage`; `ota` → `supervisor`; `remote_cmd` → `supervisor`; `gw_tasks` → `rmx_codec`. Many of the others are edges the wiki's target graph leaves out on purpose (`gw_tasks`, `settings`) or never drew (`app_main` initialising every module).
- 15 `requires`: the manifest gives no component `idf_requires` yet.

The gap is mostly between the sketch and a manifest precise enough to enforce. Closing it is the pilot's work (rmx-lt/rmx-mower-gateway#120).

## 6. Diagrams

```
python plugin/tools/generate_diagrams.py --project <project root> [--world FILE] [--manifest DIR] [--out DIR]
python plugin/tools/generate_diagrams.py --project <project root> --check
python plugin/tools/compare_diagrams.py --project <project root> [DIAGRAM ...]
```

The generator writes one Mermaid flowchart per diagram skill (§9.2) into `--out` (default `.esp-architecture/diagrams/`), each file named after its skill: `context-diagram.md`, `hardware-block-diagram.md`, `software-block-diagram.md`, `organigram.md`, `layering-diagram.md`, `interface-diagram.md`. It reads the brief's `world.yaml` for the system, context and hardware, and the manifest for the design. Styles come only from each skill's `classes.yaml` (the interface diagram has no skill yet, so its three classes `entry`, `api` and `main` are in `generate_diagrams.py`) (class name → `classDef`); nothing is styled inline except the badges of shared blocks (SWB-15), so the generated and the hand-drawn diagram use the same classes. A shared block gets no lines: it shows its badge before its name, and each block that depends on it shows the badge on a line under its name.

The interface diagram (`flowchart LR`) draws each feature and core group as a dashed box. Inside it sit its api headers (class `api`, blue border) and its components; a component with interface headers is a box holding them, one without is a plain box. `main` stands outside every group. A solid arrow goes from each component to each header in its `uses`, a dashed arrow from a header to each header it includes, and a thick arrow `implements` from the component that implements an api header. Arrows between groups end only on api headers, because the checker fails any other. `--check` and `compare_diagrams.py` cover it like the other diagrams.

| Diagram | Drawn from | Shows |
|---|---|---|
| Context | `system`, `context` | The device as one box (`subject`), each actor a box with its name and the class of its kind; flows top down in the order they first name each party, both ways between two parties on one double arrow whose label is the `↓` part, then `<hr/>` and the `↑` part, each wrapped at commas |
| Hardware block | `hardware` | The processor as one box (`processor`), each device it talks to directly outside it (`device`), one line per bus or radio labelled with its peripheral; devices on a shared bus are `shared` (GPIO, ADC and PWM exempt) |
| Software block | `hardware`, `aspects`, `subsystems`, `components` | Devices outside the processor, each holding its aspect groups; in the processor the communication boxes (`bus`) and one box per subsystem with its class, a container of its components in a grid of two rows when it has several; lines from aspect to bus, from bus to the subsystem whose components drive it, and between subsystems whose components use each other's headers |
| Organigram | `components`, `uses`, `tasks`, `isrs` | One arrow per used component (the owner of a used header), from the one that directs; `main`, drivers (components of a driver subsystem) and `shared` (more than one boss) marked; a task table follows |
| Layering | `layers`, `components` | One subgraph per layer from the top, each box titled with its ID with spaces; the communication boxes the components use in the bottom one; a line from each component to what it uses; `large` where more than one uses it |

`--check` exits 1 when a file is missing or differs from what the inputs generate.

`compare_diagrams.py` compares each draft in `.esp-architecture/draft/` with the generated diagram of the same name as graphs: boxes by their label under the labels of the subgraphs around them, lines with their kind and label, and classes. Ids, layout, empty pad boxes, invisible links and the order of lines are ignored, and `<br/>` breaks in a title are spaces. Exit 0 when all match, 1 with one difference per line.

A manifest with schema errors is refused. Rule errors (an upward edge, a cycle) only warn, so a design under discussion can still be drawn; the checker is what blocks.

Example, rendered on GitHub: `examples/gateway/diagrams/`.

## 7. Requirements

Every functional requirement is in one feature or core group of the manifest. The manifest is the record of the design: its structure and its component and file names hold each decision. There are no decision records, and the code and its comments do not cite requirement IDs.

**Requirements are the source of truth.** The manifest, documentation and issues reference requirement IDs. A requirement never points at them. A new feature starts with its requirement, and its issue and the feature in `features.yaml` cite the ID. A requirement can name an outside specification it relies on (an interface contract, a standard), but not the project's own code or pages.

**Requirements change with the project.** They can be reworded, merged, split, moved, renumbered or removed as development teaches more. Before you add a requirement, review the existing ones: update one that already covers the need instead of adding a near-duplicate. When an ID changes or disappears, update the manifest in the same change. `check_records.py` reports a manifest entry that cites an ID that is no longer in `requirements.md`.

| File | Format |
|---|---|
| `.esp-architecture/brief/requirements.md` | Tables with the columns `ID \| Title \| Requirement`, one row per requirement: its ID in the first cell: `F-REQ-nnn` for a functional requirement (what the system does) or `NF-REQ-nnn` for a non-functional one (how well it does it, and the limits it fits in), a short title, and what is required and why (the outcome, not how it is built). `##` headings can group the tables by area |

The manifest cites them: `requirements` on each feature and core group, and optional `requirements` on a component.

Check:

```
python plugin/tools/check_records.py --project <project root>
```

Exit 0 when the requirements trace through the manifest, 1 with one error per line. It refuses an invalid manifest (§4), which already refuses a requirement in two features or core groups, and reports:

- a requirement ID in the manifest that is not in `requirements.md`;
- an `F-REQ` that is in no feature or core group. An `NF-REQ` is a quality across the firmware and needs no group;
- an ID used twice in `requirements.md`.

## 8. Rule catalog

`plugin/rules/rules.yaml` holds the architecture rules, each with an ID (`RULE-nnn`), an area, the rule, its rationale, `checked_by` (the tool that enforces it, or `review` when a person or agent must judge it) and, where public, Espressif links in `see`.

| Area | Rules | Enforced by a tool |
|---|---|---|
| dependencies | 001 layers point down, 002 no cycles, 003 one ESP-IDF component per component, 004 REQUIRES/PRIV_REQUIRES match the design, 005 main lists its requirements, 006 includes only from dependencies | 001–004, 006 (validator, checker); 005 by review |
| hardware | 010 bus driver apart from device drivers, 011 one driver per shared bus, which owns it, 012 drivers as adapters with a uniform interface, 013 components named for the role, not the chip | 011 is marked `shared` in the hardware block diagram; 012 verbs by the checker, behavior by review; the rest by review |
| interfaces | 020 private state, 021 public headers (api and component interface) are the interface and the only edges, 022 a component initializes what it depends on and every api has `_init`, 023 small interfaces, 024 application logic testable on a host, 025 snake_case names | 020 no non-const extern (checker), the rest by review; 021, 025 (validator, checker); 022 `_init` (checker), the rest by review; the others by review |
| structure | 030 subsystems drawn as blocks holding their components, 031 subsystems bundle what is used together, 032 combine or split by use, 033 shared resources have an owner, 034 features and core with derived folders | 030, 034 (validator, checker, generator), 033 marked `shared` in the organigram; 031 is planned as a check ([#15](https://github.com/jRmx0/esp-architecture/issues/15)) |
| concurrency | 040 short interrupt handlers that hand work to tasks, 041 interrupts only when timing needs them, 042 shared data protected, 043 priorities follow importance | review |

Rules come from published embedded-systems design guidance and the ESP-IDF documentation; the exact sources are in the maintainers' local map (§3).

## 9. Skills

The skills take a project from what it builds to architecture as code, one step at a time. Skills run in any session, one after another. A diagram skill that finds a gap in the brief runs the `brief` skill in the same session. Every skill is autonomous by default: a step is done when its check passes, the agent commits it, and the PR is the human review. The developer approves only the requirements and the hardware facts, in the `brief` skill, which gives the options and a recommendation for each. Pair mode, on request, is the old way: the developer works with each skill until satisfied, and a skill commits only when the developer asks for it (for example "Approved, commit").

1. **`brief`**: what the project builds. The only skill that reads the world: it asks the developer and may read example code.
2. **Diagram skills**, one per diagram (§9.2): they read only the brief and their own rules. The agent draws by the rules alone, or with the developer in pair mode.
3. **`manifest`**: in `init`, writes the manifest from the drafts, generates the diagrams and compares them with the drafts until they match (§4, §6). After `init`, the manifest is the only source: a change edits it and generates the diagrams again, with no draft and no comparison.
4. **`interfaces`**: writes the public headers the manifest declares, before any code: the api of each feature and core group first, then each component's interface (§4.1). It writes no `.c` file and runs `check_architecture.py` until the only findings are missing components (§5).
5. **`work-packages`**: turns the missing components into work packages, one issue per component, in build order. `plugin/tools/work_packages.py` derives the order from the `uses` graph, so lower layers and core come first and `main` comes last. Each package runs as one task on its own branch and PR ([Workflow](Workflow.md)).

The **`orchestrator`** skill has two modes ([Workflow](Workflow.md)). `init`, for a project without `.esp-architecture/`, runs every step in one session, checks each step, commits it, sends open questions back to `brief` before the next step, and ends with an architecture-only PR. In pair mode it starts each skill as a worker session the developer opens instead (one at a time, same checkout and branch; where the host cannot start sessions it names the skill to run), checks what the worker left, and writes nothing under `.esp-architecture/` itself. `modify`, for a big change to an existing `.esp-architecture/`, runs the affected skills (`brief`, `manifest`, `interfaces`, never a diagram skill) itself in one session and ends with the architecture commit.

### 9.1 The brief: `.esp-architecture/brief/`

The brief is the ground truth. Example code (any code the developer points to: the project's old code, a tag, other projects) saves questions; it is not truth and never a starting point for the new code: nothing is checked against it, and a fact needs no reference to its source. A line belongs in the brief when the developer could say it without any design in mind; everything about how the project is built is design.

| File | Holds |
|---|---|
| `brief.md` | `## Purpose`, `## Scenarios` (`### SC-nn Title`, start to end, failures included), `## Out of scope`, `## Glossary` |
| `world.yaml` | `system`; `context` (actors and flows); `hardware` as given (processor, buses, devices; `open: true` while not chosen); `interfaces` that cross the device's edge. Schema: `plugin/schema/world.schema.json` |
| `requirements.md` | Functions (`F-REQ-nnn`) and qualities and limits (`NF-REQ-nnn`), format in §7 |
| `open-questions.md` | Questions later skills could not answer from the brief |

**Interfaces** carry how far the design may change them: `change: fixed` when a third party defines them (the design adapts), `change: evolving` when we define them with the rest of the system (a change is proposed as an open question). `owner` says who defines one and `other_side` who else must change with it. Interfaces between the device's own blocks are design, not brief.

**Open questions.** Only the brief skill writes `brief/`, with one exception: any skill may add a question to `open-questions.md`, as `## <question>` with the lines `- Asked by: <skill>` and `- Blocks: <what it cannot finish>`. Only the brief skill removes one: when the developer asks to commit, in one commit that changes the brief and deletes the question, its message quoting the question, so `git log -- .esp-architecture/brief` keeps the trail. The file holds only unanswered questions.

Check:

```
python plugin/tools/validate_brief.py --project <project root>
```

Exit 0 when the brief is well formed, 1 with one error per line: `world.yaml` against its schema, ids unique, references declared (a device's buses, a flow's actors, an interface's `between`), hardware with devices or `open: true`; `brief.md`'s four sections and unique scenario IDs; requirement rows present and unique; each open question with both lines.

### 9.2 Diagram skills: `.esp-architecture/draft/`

Each diagram has its own skill, with its own self-contained rules (`plugin/skills/<skill>/rules.md`, each rule `### ABC-nn Title`, the rule and a `**Why:**` line) and its own classes (`plugin/skills/<skill>/classes.yaml`: class name → Mermaid `classDef` style and what it marks; a new kind of box gets a new class, never an inline style). A skill reads only the brief (the organigram and layering skills also the earlier drafts), draws by its rules (in pair mode, with the developer using the mermaid-helper plugin), and writes the final Mermaid source into `.esp-architecture/draft/<skill>.md`, the place for hand-written content before it is formalized. Information the brief lacks becomes an open question (§9.1), never an invented fact. Rule sources are kept like the catalog's (§3): `tools/check_sources.py` covers every skill's `rules.md`.

| Skill | Draws | Rules |
|---|---|---|
| `context-diagram` | The device as one box, the parties around it and what flows between them | `CTX-nn` |
| `hardware-block-diagram` | The processor and the devices it talks to directly, wired or over its own radio, one line per bus; no software | `HWB-nn` |
| `software-block-diagram` | From the hardware to the product function: communication boxes, device aspects, drivers and the blocks above them, each block owned by the one that writes it | `SWB-nn` |
| `organigram` | Who directs whom, from `main` down to the drivers; parts with more than one boss marked | `ORG-nn` |
| `layering-diagram` | The layers from the communication boxes up, each box joined to what it uses; candidates to merge, group or split | `LAY-nn` |

## 10. Use with pstack

esp-architecture and the pstack plugin work together. Each plugin owns one layer.

| Plugin | Owns |
|---|---|
| esp-architecture | What the firmware must do and where code lives: the requirements and hardware facts (brief), the manifest, the public headers, the blocking checker and its hooks, and the work packages. |
| pstack | How one task runs: reproduce, change, prove it with real output, review. It also owns the rules for comments (`/pstack:no-comments`). |

- A work package is one `/pstack:poteto-mode` task ([Workflow](Workflow.md)). The package issue says what to build and when it is done. pstack runs the task.
- pstack's `/architect` shapes the code inside one component. It does not add, merge or move components. That is a change to the manifest, through the `manifest` skill, and the checker enforces it.
- No esp-architecture skill repeats a pstack step. A skill names its own checks (validators, checker, generator) and leaves the proof and the review of code to pstack.
- The eval suite installs pstack in every arm, so it measures what esp-architecture adds on top of pstack ([Evals](Evals.md)).
