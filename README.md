> **Moved.** This plugin now lives in [jRmx0/plugins](https://github.com/jRmx0/plugins), folder `plugins/espstack`. Install it with `claude plugin marketplace add jRmx0/plugins` and `claude plugin install espstack@plugins`. This repo is archived.

# espstack

A Claude Code plugin that makes the architecture of an ESP-IDF project code that agents cannot quietly break. A project describes its layers, components and allowed dependencies in the manifest folder `.espstack/architecture/manifest/`; the ESP-IDF build and a blocking checker enforce it, every decision is backed by requirements and rules, and diagrams (context, block, organigram, layering) are generated from the same file.

Scope: architecture only, ESP-IDF framework only (PlatformIO `framework = espidf` or `idf.py`). The code starts from an empty tree: you write the architecture first, then the code. A project that has code uses it only as example code for the brief, and the old code is not migrated (see [wiki/Workflow.md](wiki/Workflow.md)).

espstack is an independent extension of pstack, not part of it, and it needs pstack installed. Architecture is its first area.

Status: early. The plan is [epic #1](https://github.com/jRmx0/espstack/issues/1).

Documentation: [wiki/Home.md](wiki/Home.md).

## Install

In Claude Code:

```
/plugin install espstack --marketplace jRmx0/espstack
```

From a local clone: `/plugin marketplace add <path to clone>`, then `/plugin install espstack@espstack`.

Then start with `/espstack:esp-mode`.

## License

Apache-2.0, see [LICENSE](LICENSE).
