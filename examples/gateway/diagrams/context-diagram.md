# Context diagram

Generated from examples/gateway/world.yaml and examples/gateway/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

The device and the world around it.

```mermaid
flowchart TD
  n_system["rmx-mower-gateway"]
  n_rmx_server["rmx_server"]
  n_ntrip_caster["ntrip_caster"]
  n_autopilot["autopilot"]
  n_installer["installer"]
  n_operator["operator"]
  n_system <-- "↓ state, telemetry<hr/>↑ commands, firmware" --> n_rmx_server
  n_system <-- "↓ GGA<hr/>↑ RTCM" --> n_ntrip_caster
  n_system <-- "↓ corrections, frames<hr/>↑ frames, GGA" --> n_autopilot
  n_installer -- "certificate" --> n_system
  n_operator -- "commands" --> n_rmx_server
  classDef subject stroke-width:3px
  class n_system subject
  classDef person fill:none,stroke:#888
  class n_installer,n_operator person
  classDef system fill:none,stroke:#58a6ff,stroke-width:2px
  class n_rmx_server,n_ntrip_caster system
  classDef device fill:none,stroke:#3fb950,stroke-width:2px
  class n_autopilot device
```
