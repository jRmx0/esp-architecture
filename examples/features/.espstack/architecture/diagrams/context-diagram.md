# Context diagram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

The device and the world around it.

```mermaid
flowchart TD
  n_system["features demo"]
  n_developer["developer"]
  n_system -- "samples" --> n_developer
  classDef subject stroke-width:3px
  class n_system subject
  classDef person fill:none,stroke:#888
  class n_developer person
```
