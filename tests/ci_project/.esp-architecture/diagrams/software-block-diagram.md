# Software block diagram

Generated from .esp-architecture/brief/world.yaml and .esp-architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

From the hardware to the product function.

```mermaid
flowchart TD
  n_button["button"]
  subgraph cpu_box["ESP32"]
    n_gpio["GPIO"]
    subgraph n_core["core"]
      n_keys["keys"]
      n_ui["ui"]
      n_keys ~~~ n_ui
    end
  end
  n_gpio --- n_button
  classDef bus stroke:#58a6ff,stroke-width:2px
  class n_gpio bus
  classDef device fill:none,stroke:#888
  class n_button device
```
