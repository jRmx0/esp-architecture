# Organigram

Generated from world.yaml and architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Who directs whom, from the top down (`depends_on`). Shared, more than one boss: gw_link, mqtt_link, rmx_codec, settings.

```mermaid
flowchart TD
  subgraph n_cellular["cellular"]
    n_cell["cell"]
    n_board["board"]
  end
  subgraph n_server_link["server_link"]
    n_mqtt_link["mqtt_link"]
    n_remote_cmd["remote_cmd"]
    n_ota["ota"]
    n_metrics["metrics"]
    n_monitor["monitor"]
    n_usage["usage"]
    n_devcert["devcert"]
  end
  subgraph n_autopilot_link["autopilot_link"]
    n_board_link["board_link"]
    n_ntrip["ntrip"]
    n_bl_uart["bl_uart"]
  end
  subgraph n_app["app"]
    n_app_main["app_main"]
    n_supervisor["supervisor"]
    n_gwstate["gwstate"]
  end
  subgraph n_platform["platform"]
    n_rmx_codec["rmx_codec"]
    n_settings["settings"]
    n_gw_tasks["gw_tasks"]
    n_gw_link["gw_link"]
  end
  n_uart0_console["UART0"]
  n_uart_modem["UART1"]
  n_gpio_board["GPIO"]
  n_uart2_board["UART2"]
  n_app_main --> n_supervisor
  n_supervisor --> n_gw_link
  n_supervisor --> n_mqtt_link
  n_supervisor --> n_cell
  n_supervisor --> n_ota
  n_supervisor --> n_gwstate
  n_supervisor --> n_metrics
  n_supervisor --> n_ntrip
  n_mqtt_link --> n_devcert
  n_mqtt_link --> n_usage
  n_mqtt_link --> n_gw_link
  n_board_link --> n_bl_uart
  n_board_link --> n_mqtt_link
  n_board_link --> n_rmx_codec
  n_board_link --> n_gw_link
  n_ntrip --> n_board_link
  n_ntrip --> n_settings
  n_ntrip --> n_gw_link
  n_ntrip --> n_rmx_codec
  n_remote_cmd --> n_mqtt_link
  n_remote_cmd --> n_rmx_codec
  n_ota --> n_mqtt_link
  n_ota --> n_remote_cmd
  n_ota --> n_rmx_codec
  n_gwstate --> n_settings
  n_metrics --> n_mqtt_link
  n_devcert --> n_settings
  n_cell --> n_board
  n_cell --> n_gw_link
  n_devcert --> n_uart0_console
  n_cell --> n_uart_modem
  n_cell --> n_gpio_board
  n_bl_uart --> n_uart2_board
  n_board --> n_gpio_board
  classDef bus stroke:#58a6ff,stroke-width:2px
  class n_uart0_console,n_uart_modem,n_gpio_board,n_uart2_board bus
  classDef shared stroke:#d98e04,stroke-width:2px
  class n_gw_link,n_mqtt_link,n_rmx_codec,n_settings shared
  classDef owner fill:#8884,stroke:#aaa,stroke-width:2px
  class n_cellular,n_server_link,n_autopilot_link,n_app,n_platform owner
```

| Task | Component | Priority | Stack |
|---|---|---|---|
| `ntrip` | ntrip | 6 | 4096 |
| `cell_wd` | cell | 5 | 4096 |
| `remote_cmd` | remote_cmd | 4 | 6144 |
| `supervisor` | supervisor | 3 | 6144 |
| `gw_tick` | metrics | 3 | 6144 |
| `ota` | ota | 3 | 12288 |
| `devcert` | devcert | 3 | 6144 |
| `gw_signal` | metrics | 2 | 4096 |
