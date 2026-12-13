# Interface diagram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Each feature and core group with its api headers and its components; an arrow from a user to the header it uses, a dashed arrow from a header to the headers it includes, a thick arrow from the component that implements an api header to it.

```mermaid
flowchart LR
  subgraph e_input["input (feature)"]
    n_keys["keys"]
  end
  n_main["main"]
  classDef entry fill:none,stroke:#888,stroke-dasharray:3 3
  class e_input entry
  classDef main stroke-width:3px
  class n_main main
```
