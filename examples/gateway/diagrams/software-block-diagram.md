# Software block diagram

Generated from world.yaml and architecture.yaml by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

From the hardware to the product function.

```mermaid
flowchart TD
  n_sim7600["SIM7600 modem"]
  n_user_led["user LED"]
  n_autopilot_board["autopilot board"]
  n_ch9102["USB-UART bridge"]
  subgraph cpu_box["ESP32-WROVER-E"]
    n_uart_modem["UART1"]
    n_uart2_board["UART2"]
    n_uart0_console["UART0"]
    n_gpio_board["GPIO"]
    subgraph n_cellular["cellular"]
      n_cell["cell"]
      n_board["board"]
      n_cell ~~~ n_board
    end
    subgraph n_server_link["server_link"]
      n_mqtt_link["mqtt_link"]
      n_remote_cmd["remote_cmd"]
      n_ota["ota"]
      n_metrics["metrics"]
      n_monitor["monitor"]
      n_usage["usage"]
      n_devcert["devcert"]
      p_n_mqtt_link[" "]
      n_mqtt_link ~~~ n_monitor
      n_remote_cmd ~~~ n_usage
      n_ota ~~~ n_devcert
      n_metrics ~~~ p_n_mqtt_link
    end
    subgraph n_autopilot_link["autopilot_link"]
      n_board_link["board_link"]
      n_ntrip["ntrip"]
      n_bl_uart["bl_uart"]
      p_n_board_link[" "]
      n_board_link ~~~ n_bl_uart
      n_ntrip ~~~ p_n_board_link
    end
    subgraph n_app["app"]
      n_app_main["app_main"]
      n_supervisor["supervisor"]
      n_gwstate["gwstate"]
      p_n_app_main[" "]
      n_app_main ~~~ n_gwstate
      n_supervisor ~~~ p_n_app_main
    end
    subgraph n_platform["platform"]
      n_rmx_codec["rmx_codec"]
      n_settings["settings"]
      n_gw_tasks["gw_tasks"]
      n_gw_link["gw_link"]
      n_rmx_codec ~~~ n_gw_tasks
      n_settings ~~~ n_gw_link
    end
  end
  n_uart_modem --- n_sim7600
  n_gpio_board --- n_sim7600
  n_gpio_board --- n_user_led
  n_uart2_board --- n_autopilot_board
  n_uart0_console --- n_ch9102
  n_uart0_console --- n_server_link
  n_uart_modem --- n_cellular
  n_gpio_board --- n_cellular
  n_uart2_board --- n_autopilot_link
  n_app --- n_platform
  n_app --- n_server_link
  n_app --- n_cellular
  n_app --- n_autopilot_link
  n_platform --- n_server_link
  n_autopilot_link --- n_server_link
  n_autopilot_link --- n_platform
  n_cellular --- n_platform
  classDef bus stroke:#58a6ff,stroke-width:2px
  class n_uart_modem,n_uart2_board,n_uart0_console,n_gpio_board bus
  classDef device fill:none,stroke:#888
  class n_sim7600,n_user_led,n_autopilot_board,n_ch9102 device
  classDef pad fill:none,stroke:none
  class p_n_mqtt_link,p_n_board_link,p_n_app_main pad
```
