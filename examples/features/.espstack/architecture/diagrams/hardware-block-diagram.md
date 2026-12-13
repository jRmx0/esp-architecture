# Hardware block diagram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

The processor and the devices it talks to directly, one line per bus or radio.

```mermaid
flowchart LR
  cpu_box["ESP32"]
  classDef processor stroke-width:3px
  class cpu_box processor
```
