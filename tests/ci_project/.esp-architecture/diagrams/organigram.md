# Organigram

Generated from .esp-architecture/brief/world.yaml and .esp-architecture/manifest/architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Who directs whom, from the top down (`depends_on`).

```mermaid
flowchart TD
  subgraph n_core["core"]
    n_ui["ui"]
    n_keys["keys"]
  end
  classDef owner fill:#8884,stroke:#aaa,stroke-width:2px
  class n_core owner
```
