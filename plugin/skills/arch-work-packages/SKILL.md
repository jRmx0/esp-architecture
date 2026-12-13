---
name: arch-work-packages
description: Turn an ESP-IDF project's missing components into work packages in build order, one issue each. Run them one after another until every component has code.
disable-model-invocation: true
---

# Work packages

One work package is one missing component: one issue, one branch, one PR. The order comes from `work_packages.py` and is never stored, so run it again after each merge and each manifest change.

This skill writes no code and never edits the manifest. Before you start, `check_architecture.py --project .` exits 0. If it reports `absent`, run `arch-interfaces` first.

## Steps

1. Run `python <plugin>/tools/work_packages.py --project .`. Each package has its folder, the headers it implements, the components it uses, the packages it comes `after`, and its requirements. With 0 packages, the work is done.
2. Open one issue per package that has none. Its title is `Work package: <component>` and its label `work-package`. If the label is missing, create it. The body holds:
   - Goal: implement `<component>` in `<folder>`.
   - The headers it implements and the components it uses.
   - Requirements: the IDs, each with its title from `brief/requirements.md`.
   - After: the issues of the packages in `after`.
   - Done when: `check_architecture.py --project .` exits 0 without `<component>` as missing, and the firmware builds.
3. Run the first package as `/pstack:poteto-mode Do issue <issue URL>`. The task writes the component's `.c` files and its `CMakeLists.txt`. It calls every function of the headers it uses and defines every function of the api headers it implements.
4. Before the merge, run `check_architecture.py --project .` and `generate_diagrams.py --project . --check`.
5. If a package shows that the plan is wrong, run playbook `arch-change` in the same PR.
6. After the merge, go back to step 1. Open issues for new packages. Close the issue of a package that is gone, with a comment that names the manifest change. Update `After` in the open issues.
