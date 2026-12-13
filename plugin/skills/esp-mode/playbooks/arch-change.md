# Arch change

A change to an existing `.espstack/architecture/`. The drafts and the diagram rules take no part.

1. Read what changes from the request.
2. If a requirement or a hardware fact changes, run `arch-brief`. A new feature starts here, with its requirement.
3. Run `arch-manifest` in change mode.
4. If a header is added, moved or removed, run `arch-interfaces`.
5. Run every check: `validate_brief.py`, the change-mode checks of `arch-manifest`, and `check_architecture.py --project .`.
6. Commit the architecture in one commit, before any code commit.

The code follows in the same PR. If the change only adds components, the PR can hold only the architecture, because CI passes while they are missing. If it moves or renames components that have code, the code follows on the same branch, and CI fails until it does.
