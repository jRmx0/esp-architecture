# Interface diagram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Each feature and core group with its api headers and its components; an arrow from a user to the header it uses, a dashed arrow from a header to the headers it includes, a thick arrow from the component that implements an api header to it.

```mermaid
flowchart LR
  subgraph e_sensing["sensing (feature)"]
    h_sensing["sensing.h"]
    subgraph n_sensing_filter["sensing filter"]
      h_sensing_filter["sensing_filter.h"]
    end
    n_sensing_sampler["sensing sampler"]
  end
  subgraph e_reporting["reporting (feature)"]
    h_reporting["reporting.h"]
    n_reporting_printer["reporting printer"]
  end
  subgraph e_platform["platform (core)"]
    h_platform["platform.h"]
    n_platform_clock["platform clock"]
  end
  n_main["main"]
  n_main --> h_platform
  n_main --> h_sensing
  n_main --> h_reporting
  n_reporting_printer --> h_sensing
  n_reporting_printer --> h_platform
  n_sensing_sampler --> h_sensing_filter
  n_sensing_sampler --> h_platform
  n_sensing_sampler ==>|implements| h_sensing
  n_reporting_printer ==>|implements| h_reporting
  n_platform_clock ==>|implements| h_platform
  classDef entry fill:none,stroke:#888,stroke-dasharray:3 3
  class e_sensing,e_reporting,e_platform entry
  classDef api stroke:#58a6ff,stroke-width:2px
  class h_sensing,h_reporting,h_platform api
  classDef main stroke-width:3px
  class n_main main
```
