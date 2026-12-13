# Software block diagram

Generated from .espstack/architecture/brief/world.yaml and .espstack/architecture/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

From the hardware to the product function.

```mermaid
flowchart TD
  subgraph cpu_box["ESP32"]
    subgraph n_firmware["firmware"]
      n_platform_clock["platform clock"]
      n_reporting_printer["reporting printer"]
      n_sensing_filter["sensing filter"]
      n_sensing_sampler["sensing sampler"]
      n_platform_clock ~~~ n_sensing_filter
      n_reporting_printer ~~~ n_sensing_sampler
    end
  end
```
