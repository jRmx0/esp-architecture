# Hardware block diagram

Generated from .esp-architecture/brief/world.yaml and .esp-architecture/manifest/architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

The processor and the devices it talks to directly, one line per bus or radio.

```mermaid
flowchart LR
  cpu_box["ESP32"]
  n_button["button"]
  cpu_box ---|"GPIO"| n_button
  classDef processor stroke-width:3px
  class cpu_box processor
  classDef device fill:none,stroke:#888
  class n_button device
```
