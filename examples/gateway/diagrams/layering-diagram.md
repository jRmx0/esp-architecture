# Layering diagram

Generated from world.yaml and architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Layers from the top; each box joined to what it uses below.

```mermaid
flowchart TD
  subgraph n_l4_app["l4_app"]
    n_app_main["app_main"]
    n_supervisor["supervisor"]
  end
  subgraph n_l3_services["l3_services"]
    n_mqtt_link["mqtt_link"]
    n_board_link["board_link"]
    n_ntrip["ntrip"]
    n_remote_cmd["remote_cmd"]
    n_ota["ota"]
    n_gwstate["gwstate"]
    n_metrics["metrics"]
    n_monitor["monitor"]
    n_usage["usage"]
    n_devcert["devcert"]
  end
  subgraph n_l2_codecs["l2_codecs"]
    n_rmx_codec["rmx_codec"]
  end
  subgraph n_l1_links["l1_links"]
    n_cell["cell"]
    n_bl_uart["bl_uart"]
  end
  subgraph n_l0_platform["l0_platform"]
    n_board["board"]
    n_settings["settings"]
    n_gw_tasks["gw_tasks"]
    n_gw_link["gw_link"]
    n_uart0_console["UART0"]
    n_uart_modem["UART1"]
    n_gpio_board["GPIO"]
    n_uart2_board["UART2"]
  end
  n_l4_app ~~~ n_l3_services
  n_l3_services ~~~ n_l2_codecs
  n_l2_codecs ~~~ n_l1_links
  n_l1_links ~~~ n_l0_platform
  n_app_main --- n_supervisor
  n_supervisor --- n_gw_link
  n_supervisor --- n_mqtt_link
  n_supervisor --- n_cell
  n_supervisor --- n_ota
  n_supervisor --- n_gwstate
  n_supervisor --- n_metrics
  n_supervisor --- n_ntrip
  n_mqtt_link --- n_devcert
  n_mqtt_link --- n_usage
  n_mqtt_link --- n_gw_link
  n_board_link --- n_bl_uart
  n_board_link --- n_mqtt_link
  n_board_link --- n_rmx_codec
  n_board_link --- n_gw_link
  n_ntrip --- n_board_link
  n_ntrip --- n_settings
  n_ntrip --- n_gw_link
  n_ntrip --- n_rmx_codec
  n_remote_cmd --- n_mqtt_link
  n_remote_cmd --- n_rmx_codec
  n_ota --- n_mqtt_link
  n_ota --- n_remote_cmd
  n_ota --- n_rmx_codec
  n_gwstate --- n_settings
  n_metrics --- n_mqtt_link
  n_devcert --- n_settings
  n_cell --- n_board
  n_cell --- n_gw_link
  n_devcert --- n_uart0_console
  n_cell --- n_uart_modem
  n_cell --- n_gpio_board
  n_bl_uart --- n_uart2_board
  n_board --- n_gpio_board
  classDef layer fill:none,stroke:#888,stroke-dasharray:3 3
  class n_l4_app,n_l3_services,n_l2_codecs,n_l1_links,n_l0_platform layer
  classDef bus stroke:#58a6ff,stroke-width:2px
  class n_uart0_console,n_uart_modem,n_gpio_board,n_uart2_board bus
  classDef large stroke-width:4px
  class n_gw_link,n_mqtt_link,n_rmx_codec,n_settings large
```

| Layer | Holds |
|---|---|
| `l4_app` | Init order and the supervisor |
| `l3_services` | MQTT, board link, NTRIP, commands, OTA, state, metrics |
| `l2_codecs` | Pure C, no ESP-IDF or FreeRTOS includes, host-tested |
| `l1_links` | Modem and PPP, board UART |
| `l0_platform` | Pins, NVS, task table, link state |
