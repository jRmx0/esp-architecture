# Context diagram

Generated from .esp-architecture/brief/world.yaml and .esp-architecture/manifest/architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

The device and the world around it.

```mermaid
flowchart TD
  n_system["demo"]
  n_user["user"]
  n_user -- "button press" --> n_system
  classDef subject stroke-width:3px
  class n_system subject
  classDef person fill:none,stroke:#888
  class n_user person
```
