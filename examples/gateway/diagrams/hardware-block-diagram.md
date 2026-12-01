# Hardware block diagram

Generated from world.yaml and architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

The processor and the devices it talks to directly, one line per bus or radio. The ESP32-WROVER-E module has integrated 16 MB flash and 8 MB PSRAM.

```mermaid
flowchart LR
  cpu_box["ESP32-WROVER-E"]
  n_sim7600["SIM7600 modem"]
  n_user_led["user LED"]
  n_autopilot_board["autopilot board"]
  n_ch9102["USB-UART bridge"]
  cpu_box ---|"UART1"| n_sim7600
  cpu_box ---|"GPIO"| n_sim7600
  cpu_box ---|"GPIO"| n_user_led
  cpu_box ---|"UART2"| n_autopilot_board
  cpu_box ---|"UART0"| n_ch9102
  classDef processor stroke-width:3px
  class cpu_box processor
  classDef device fill:none,stroke:#888
  class n_sim7600,n_user_led,n_autopilot_board,n_ch9102 device
```
