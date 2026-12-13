---
name: arch-interfaces
description: Write an ESP-IDF project's public headers before any code, from its manifest. First the api headers of each feature and core group (<entry>_api/include), then the interface headers of each component (impl/<id>/include). Use after the arch-manifest skill, when the developer wants the interfaces written, or when a header in the manifest has no file yet. Writes no .c files and runs check_architecture.py until the only findings are missing components.
---

# Interfaces

Writes the real header files the manifest declares, before any code. The manifest holds the names and the edges; the headers hold the functions and the types. The agent writes them one header at a time, so that the code that comes later has a contract to meet. In pair mode, on request, the developer agrees each header.

## Boundaries

- **Read the brief, the drafts and the manifest** (`.espstack/architecture/brief/`, `draft/`, `manifest/`), never the project's code. A fact a header needs that none of them holds becomes an open question in `brief/open-questions.md` (`- Asked by: arch-interfaces`, `- Blocks: ...`); run the arch-brief skill in this session to answer it.
- **Write only header files**: `components/<features|core>/<id>/<id>_api/include/*.h` for an api and `components/<features|core>/<id>/impl/<component>/include/*.h` for a component's interface (`main/` has none). No `.c` file, no `CMakeLists.txt`: the code comes after the headers, and the build files come with it.
- **Never edit the manifest.** A header the manifest does not declare, a missing `includes`, `uses` or `implemented_by`, or a header that no user needs goes back to the arch-manifest skill, which runs in this session before this one goes on. A header and its declaration stay in step.

## What the manifest says

Each header is declared once, at one of two levels:

| Level | Declared in | File | Used by |
|---|---|---|---|
| api of a feature or core group | `features.yaml`, `api: [{header, includes, implemented_by}]` | `<entry>_api/include/<header>` | other entries and `main` |
| interface of a component | the component's file, `interfaces: [{header, includes}]` | `impl/<id>/include/<header>` | components of the same entry |

`includes` lists the declared headers of the same level that this header extends or joins; write exactly those as `#include` lines. `uses` in a component's file lists every header of another component it includes, and it is the only way an edge exists.

## Rules for every header

Follow all of them; name the rule's ID when you explain a choice.

- **One interface, one header** (RULE-021). A header is named `<id>.h` or `<id>_<role>.h` (an api header: `<entry>.h` or `<entry>_<role>.h`), and the name is unique in the project (RULE-025). Each user includes the smallest header that holds what it uses.
- **Full use** (RULE-021). A user calls every function its headers declare, including those of the headers they include, and the checker fails an `unused` function. So put a function in a header only when every user of that header calls it; when two users need different parts, split the header, or make the larger one include the smaller. A header that nobody uses fails the validator.
- **Names** (RULE-025). A function is `<header without .h>_<verb>`. Types and macros start with the same prefix. The checker fails a function without the prefix (`verb`).
- **`_init`** (RULE-022). Every api header declares `<header without .h>_init`, safe to call twice, and the comment says so. The component that implements the api calls the `_init` of the components it uses.
- **Driver shape** (RULE-012). In the layer marked `drivers: true`, the functions of a component's interface header are `<header>_open`, `_close`, `_read`, `_write` or `_ioctl_<action>`, nothing else: one typed function per action. The comments say that open is safe to call twice, that close brings the hardware to its safe state, and that recovery is close then open. Api headers are not bound to these verbs.
- **Close** (RULE-012). A component that owns recovery gets its close function in its own header `<id>_close.h`, declared in the manifest and used only by the component that recovers it. The one function in it is `<id>_close`, the one exception to the prefix rule (RULE-025), and the checker allows nothing else in that header. Add the header only when a component needs it.
- **No shared variables** (RULE-020). A header declares no non-const `extern` variable. State is behind functions.
- **Small data** (RULE-023). Each interface can be described in a few sentences. Pass handles and small structs, not the component's internals.
- **Scope** (RULE-021). A header includes only headers of its own component, or of components it lists in `uses`. It includes no ESP-IDF header unless the component's `idf_requires` has it, and prefers its own types over them.

## What a header holds

```c
#pragma once

#include "esp_err.h"        /* only what a prototype needs */

#ifdef __cplusplus
extern "C" {
#endif

typedef struct { int value; } sensing_sample_t;

/** Prepare the feature. Safe to call twice. */
esp_err_t sensing_init(void);

esp_err_t sensing_read(sensing_sample_t *out);

#ifdef __cplusplus
}
#endif
```

One prototype per declaration. The only comment this skill requires is the one RULE-022 asks for on `_init`. Other comments follow pstack's `/pstack:no-comments`. The checker reads prototypes with a regex over the text without comments, so keep declarations plain: no function-like macros that expand to a declaration, no function-pointer-returning prototypes, no declarations hidden behind `#if`.

## Steps

1. Read the brief, the manifest (`features.yaml`, every component file) and any header that already exists. List which declared headers have no file yet; work on those.
2. **Apis first.** For each feature and core group, write its api headers, in the order the dependencies allow (core first, then the features that use it). For each header, work out from the brief and the manifest what its users need, and write the prototypes and the types with `<header>_init`. In pair mode, propose each header to the developer and agree it before the next.
3. **Then the components**, one at a time, in the order of the layers from the bottom: for each, its interface headers by the rules above. Before writing a header, check who uses it in the manifest: the functions are what those users call.
4. After each header, check it:

   ```
   python <plugin>/tools/validate_manifest.py .espstack/architecture/manifest
   python <plugin>/tools/check_architecture.py --project .
   ```

   Read the findings. `absent` is a header still to write, `undeclared` a header the manifest lacks, `unused` a function a user does not call (remove it or split the header), `verb` a name against the rules, `extern` a shared variable, `init` an api without its init. A component without a `.c` file is `missing`, which is expected and does not fail.
5. Repeat until `check_architecture.py` reports only missing components and exits 0. Do not run it while the manifest still changes: finish the arch-manifest skill first.
6. Commit the headers. In pair mode, commit them only when the developer asks for it (for example "Approved, commit"); approval alone means: go on with whatever is left. The code comes next, in a coding session that implements the headers: the checker then fails an api function that has no definition in its implementing component (`api`).
