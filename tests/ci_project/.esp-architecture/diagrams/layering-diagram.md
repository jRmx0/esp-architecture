# Layering diagram

Generated from .esp-architecture/brief/world.yaml and .esp-architecture/manifest/architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Layers from the top; each box joined to what it uses below.

```mermaid
flowchart TD
  subgraph n_app["app"]
    n_ui["ui"]
  end
  subgraph n_drivers["drivers"]
    n_keys["keys"]
  end
  n_app ~~~ n_drivers
  classDef layer fill:none,stroke:#888,stroke-dasharray:3 3
  class n_app,n_drivers layer
```

| Layer | Holds |
|---|---|
| `app` | top |
| `drivers` | bottom |
