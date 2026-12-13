---
name: arch-work-packages
description: Turn an ESP-IDF project's architecture into work packages, one issue per missing component, in build order. Run them one after another until every component has code. If every declared header exists and check_architecture.py reports only missing components, use it after the arch-interfaces skill. Also use it when the developer asks to implement the architecture, plan the code, or pick the next part to build.
---

# Work packages

The checker's missing components are the work list. One work package is one missing component. `work_packages.py` puts them in build order from the `uses` graph: a package comes after every missing component it uses, so lower layers and core come first and `main` comes last. Each package is one issue, one branch and one PR. The architecture's hooks and CI keep each package inside the plan.

## Boundaries

- Before you start, make sure that every declared header exists and that `python <plugin>/tools/check_architecture.py --project .` exits 0. If it reports `absent`, run the `arch-interfaces` skill first.
- The order is derived, never stored. Run `work_packages.py` again after each merged package and after each manifest change, and take the order from its output.
- This skill writes no code and never edits the manifest itself. A package's session writes the code. A change to the plan goes through the `arch-manifest` skill, in the same PR as the code that needs it.
- This skill says what a package builds and when it is done. pstack says how the task runs: reproduce, change, prove it with real output, review. Do not add task steps here.
- pstack's `/architect` shapes code inside one component. It does not add, merge or move components. That is a manifest change, through the `arch-manifest` skill, and the checker enforces it.
- Requirement IDs go in the issue body. They never go in the code or its comments.
- Autonomous: no developer step between packages. The only stop is a requirement or a hardware fact that the developer has not approved. Then run the `arch-brief` skill.

## Steps

1. Run the tool:

   ```
   python <plugin>/tools/work_packages.py --project .
   ```

   Each package has its folder, the headers it implements, the components it uses, the packages it comes `after`, and the requirements it serves. If it reports 0 work packages, every component has code and the work is done.

2. Open one issue per package that has no open issue. Use the title `Work package: <component>` and the label `work-package`. If the repository does not have the label, create it. The body has these lines:

   - Goal: implement `<component>` in `<folder>`, so that the checker no longer reports it as missing.
   - Headers it implements, and the components it uses, from the tool.
   - Requirements: the IDs from the tool, with each requirement's title from `.espstack/architecture/brief/requirements.md`.
   - After: the issues of the packages in `after`.
   - Done when: `check_architecture.py --project .` exits 0 and does not list `<component>` as missing, and the firmware builds.

3. Take the first package of the tool's output. Run it as one task on its own branch and PR that closes its issue. If the pstack plugin is installed, run the task as `/pstack:poteto-mode Do issue <issue URL>`, and pstack proves and reviews it. The task writes the `.c` files and the `CMakeLists.txt` of the component. The code calls every function of the headers it uses, and defines every function of the api headers it implements. The hooks run the checker after each edit.

4. Before the PR merges, run the architecture checks: `check_architecture.py --project .` and `generate_diagrams.py --project . --check`. The build is part of the task's proof.

5. If a package shows that the plan is wrong, change the plan in the same PR. Follow the small change path of `wiki/Workflow.md`: run the `arch-manifest` skill. If a header changes, also run the `arch-interfaces` skill. Commit the architecture before the code.

6. After the merge, go back to step 1. A manifest change can add, remove or reorder packages. Open an issue for each new package. Close the issue of a package that is gone, with a comment that names the manifest change. Update `After` in the open issues to match the new output.
