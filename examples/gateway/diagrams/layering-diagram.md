# Layering diagram

Generated from examples/gateway/world.yaml and examples/gateway/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Layers from the top; each box joined to what it uses below.

```mermaid
flowchart TD
  subgraph n_l4_app["l4 app"]
    n_app_main["app main"]
    n_supervisor["supervisor"]
  end
  subgraph n_l3_services["l3 services"]
    n_board_link["board link"]
    n_devcert["devcert"]
    n_gwstate["gwstate"]
    n_metrics["metrics"]
    n_monitor["monitor"]
    n_mqtt_link["mqtt link"]
    n_ntrip["ntrip"]
    n_ota["ota"]
    n_remote_cmd["remote cmd"]
    n_usage["usage"]
  end
  subgraph n_l2_codecs["l2 codecs"]
    n_rmx_codec["rmx codec"]
  end
  subgraph n_l1_links["l1 links"]
    n_bl_uart["bl uart"]
    n_cell["cell"]
  end
  subgraph n_l0_platform["l0 platform"]
    n_board["board"]
    n_gw_link["gw link"]
    n_gw_tasks["gw tasks"]
    n_settings["settings"]
    n_uart2_board["UART2"]
    n_gpio_board["GPIO"]
    n_uart_modem["UART1"]
    n_uart0_console["UART0"]
  end
  n_l4_app ~~~ n_l3_services
  n_l3_services ~~~ n_l2_codecs
  n_l2_codecs ~~~ n_l1_links
  n_l1_links ~~~ n_l0_platform
  n_app_main --- n_supervisor
  n_board_link --- n_bl_uart
  n_board_link --- n_mqtt_link
  n_board_link --- n_rmx_codec
  n_board_link --- n_gw_link
  n_cell --- n_board
  n_cell --- n_gw_link
  n_devcert --- n_settings
  n_gwstate --- n_settings
  n_metrics --- n_mqtt_link
  n_mqtt_link --- n_devcert
  n_mqtt_link --- n_usage
  n_mqtt_link --- n_gw_link
  n_ntrip --- n_board_link
  n_ntrip --- n_settings
  n_ntrip --- n_gw_link
  n_ntrip --- n_rmx_codec
  n_ota --- n_mqtt_link
  n_ota --- n_remote_cmd
  n_ota --- n_rmx_codec
  n_remote_cmd --- n_mqtt_link
  n_remote_cmd --- n_rmx_codec
  n_supervisor --- n_gw_link
  n_supervisor --- n_mqtt_link
  n_supervisor --- n_cell
  n_supervisor --- n_ota
  n_supervisor --- n_gwstate
  n_supervisor --- n_metrics
  n_supervisor --- n_ntrip
  n_bl_uart --- n_uart2_board
  n_board --- n_gpio_board
  n_cell --- n_uart_modem
  n_cell --- n_gpio_board
  n_devcert --- n_uart0_console
  classDef layer fill:none,stroke:#888,stroke-dasharray:3 3
  class n_l4_app,n_l3_services,n_l2_codecs,n_l1_links,n_l0_platform layer
  classDef bus stroke:#58a6ff,stroke-width:2px
  class n_uart2_board,n_gpio_board,n_uart_modem,n_uart0_console bus
  classDef large stroke-width:4px
  class n_mqtt_link,n_rmx_codec,n_gw_link,n_settings large
```

| Layer | Holds |
|---|---|
| `l4_app` | Init order and the supervisor |
| `l3_services` | MQTT, board link, NTRIP, commands, OTA, state, metrics |
| `l2_codecs` | Pure C, no ESP-IDF or FreeRTOS includes, host-tested |
| `l1_links` | Modem and PPP, board UART |
| `l0_platform` | Pins, NVS, task table, link state |
