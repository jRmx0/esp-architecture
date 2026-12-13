# Organigram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Who directs whom, from the top down (the headers each component uses). Shared, more than one boss: platform_clock, sensing_sampler.

```mermaid
flowchart TD
  subgraph n_firmware["firmware"]
    n_main["main"]
    n_platform_clock["platform clock"]
    n_reporting_printer["reporting printer"]
    n_sensing_filter["sensing filter"]
    n_sensing_sampler["sensing sampler"]
  end
  n_main --> n_platform_clock
  n_main --> n_sensing_sampler
  n_main --> n_reporting_printer
  n_reporting_printer --> n_sensing_sampler
  n_reporting_printer --> n_platform_clock
  n_sensing_sampler --> n_sensing_filter
  n_sensing_sampler --> n_platform_clock
  classDef main stroke-width:3px
  class n_main main
  classDef shared stroke:#d98e04,stroke-width:2px
  class n_platform_clock,n_sensing_sampler shared
  classDef owner fill:#8884,stroke:#aaa,stroke-width:2px
  class n_firmware owner
```
