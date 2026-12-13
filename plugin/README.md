# esp-architecture plugin

The shipped Claude Code plugin: skills, hooks and the checker that make an ESP-IDF project's architecture code. It reads the project's manifest folder `.esp-architecture/manifest/` (`layers.yaml`, `subsystems.yaml`, `components/<id>.yaml`, ...), where each component declares its public headers and the headers it uses, enforces the allowed dependencies between components, checks that every functional requirement is in a feature, and generates context, block, organigram and layering diagrams.

Skills: `brief`, five diagram skills, `manifest` `interfaces` and `work-packages` (from what the project builds to architecture as code, then the public headers before any code, then one issue and PR per missing component in build order), and `orchestrator`, which builds the first architecture (`init`) or makes a big change to it (`modify`). Hooks run the checker after each edit of the code and block the end of a turn while the architecture is broken. See the [wiki](https://github.com/jRmx0/esp-architecture/blob/development/wiki/Home.md) for the tools and the plan.

The public headers are written before any code, by the `interfaces` skill: the api of each feature and core group, then each component's interface. `check_architecture.py` enforces them: every declared header exists and nothing else is public, every include is a declared `uses`, a user calls every function of its headers, every api has `<header>_init`, names follow the header, drivers keep to `open`, `close`, `read`, `write` and `ioctl_<action>`, no header has a non-const `extern` variable, and `main` defines only `app_main`. It also reports bypasses: a source file under `components/` outside every declared folder, a CI workflow that differs from the template, and project settings that turn the hooks off. A component with no `.c` file yet is missing, which does not fail.

Folders come from the manifest: `main/`, `components/<features|core>/<id>/<id>_api/` (the header-only api) and `components/<features|core>/<id>/impl/<component>/`. The project's top-level `CMakeLists.txt` finds them with a glob:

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

Install: `/plugin install esp-architecture --marketplace jRmx0/esp-architecture`
