---
name: arch-interfaces
description: Write an ESP-IDF project's public headers from its manifest, before any code. The api headers of each feature and core group first, then the interface headers of each component.
disable-model-invocation: true
---

# Interfaces

The manifest holds the names and the edges. The headers hold the functions and the types, so that later code has a contract to meet.

Read the brief and the manifest, never the project's code. Write only header files: no `.c` file and no `CMakeLists.txt`. Never edit the manifest. A header it does not declare, a missing `includes`, `uses` or `implemented_by`, or a header no user needs goes back to `arch-manifest`.

## Where each header goes

| Level | Declared in | File |
|---|---|---|
| api of a feature or core group | `features.yaml`, `api: [{header, includes, implemented_by}]` | `components/<features\|core>/<id>/<id>_api/include/<header>` |
| interface of a component | the component's file, `interfaces: [{header, includes}]` | `components/<features\|core>/<id>/impl/<component>/include/<header>` |

`includes` lists the declared headers of the same level that this header extends or joins. Write exactly those as `#include` lines.

## Writing a header

The rules of area `interfaces` and RULE-012 in `<plugin>/rules/rules.yaml` hold. To meet them:

- If a user of a header does not call a function, that function does not go in the header. When two users need different parts, split the header, or make the larger one include the smaller.
- If the component's `idf_requires` does not have an ESP-IDF header, do not include it. Prefer your own types.
- Keep declarations plain, one prototype each: the checker reads them with a regex. No function-like macros that expand to a declaration, no function-pointer return types, no declarations behind `#if`.
- The only required comment is the one on `_init` that says it is safe to call twice. Other comments follow pstack's `no-comments`.

```c
#pragma once

#include "esp_err.h"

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

## Steps

1. List the declared headers that have no file yet.
2. Write the api headers first, core before the features that use it. Then the component headers, layer by layer from the bottom. The functions of a header are what its users in the manifest call.
3. After each header, run:

   ```
   python <plugin>/tools/validate_manifest.py .espstack/architecture/manifest
   python <plugin>/tools/check_architecture.py --project .
   ```

   | Finding | Means |
   |---|---|
   | `absent` | a header still to write |
   | `undeclared` | a header the manifest lacks |
   | `unused` | a function a user does not call |
   | `verb` | a bad name |
   | `extern` | a shared variable |
   | `init` | an api without its init |
   | `missing` | a component with no `.c` file yet, which does not fail |

4. Repeat until `check_architecture.py` exits 0 with only missing components.
