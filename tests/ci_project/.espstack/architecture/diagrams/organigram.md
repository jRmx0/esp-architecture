# Organigram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Who directs whom, from the top down (the headers each component uses).

```mermaid
flowchart TD
  subgraph n_core["core"]
    n_keys["keys"]
    n_main["main"]
  end
  classDef main stroke-width:3px
  class n_main main
  classDef owner fill:#8884,stroke:#aaa,stroke-width:2px
  class n_core owner
```
