# Layering diagram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Layers from the top; each box joined to what it uses below.

```mermaid
flowchart TD
  subgraph n_app["app"]
  end
  subgraph n_services["services"]
    n_reporting_printer["reporting printer"]
    n_sensing_filter["sensing filter"]
    n_sensing_sampler["sensing sampler"]
  end
  subgraph n_platform["platform"]
    n_platform_clock["platform clock"]
  end
  n_app ~~~ n_services
  n_services ~~~ n_platform
  n_reporting_printer --- n_sensing_sampler
  n_reporting_printer --- n_platform_clock
  n_sensing_sampler --- n_sensing_filter
  n_sensing_sampler --- n_platform_clock
  classDef layer fill:none,stroke:#888,stroke-dasharray:3 3
  class n_app,n_services,n_platform layer
  classDef large stroke-width:4px
  class n_platform_clock large
```

| Layer | Holds |
|---|---|
| `app` | starts the features |
| `services` | the features |
| `platform` | the core group |
