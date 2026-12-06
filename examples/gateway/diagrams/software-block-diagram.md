# Software block diagram

Generated from examples/gateway/world.yaml and examples/gateway/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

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
      n_board["board"]
      n_cell["cell"]
      n_board ~~~ n_cell
    end
    subgraph n_server_link["server link"]
      n_devcert["devcert"]
      n_metrics["metrics"]
      n_monitor["monitor"]
      n_mqtt_link["mqtt link"]
      n_ota["ota"]
      n_remote_cmd["remote cmd"]
      n_usage["usage"]
      p_n_devcert[" "]
      n_devcert ~~~ n_ota
      n_metrics ~~~ n_remote_cmd
      n_monitor ~~~ n_usage
      n_mqtt_link ~~~ p_n_devcert
    end
    subgraph n_autopilot_link["autopilot link"]
      n_bl_uart["bl uart"]
      n_board_link["board link"]
      n_ntrip["ntrip"]
      p_n_bl_uart[" "]
      n_bl_uart ~~~ n_ntrip
      n_board_link ~~~ p_n_bl_uart
    end
    subgraph n_app["app"]
      n_app_main["app main"]
      n_gwstate["gwstate"]
      n_supervisor["supervisor"]
      p_n_app_main[" "]
      n_app_main ~~~ n_supervisor
      n_gwstate ~~~ p_n_app_main
    end
    subgraph n_platform["platform"]
      n_gw_link["gw link"]
      n_gw_tasks["gw tasks"]
      n_rmx_codec["rmx codec"]
      n_settings["settings"]
      n_gw_link ~~~ n_rmx_codec
      n_gw_tasks ~~~ n_settings
    end
  end
  n_uart_modem --- n_sim7600
  n_gpio_board --- n_sim7600
  n_gpio_board --- n_user_led
  n_uart2_board --- n_autopilot_board
  n_uart0_console --- n_ch9102
  n_uart2_board --- n_autopilot_link
  n_gpio_board --- n_cellular
  n_uart_modem --- n_cellular
  n_uart0_console --- n_server_link
  n_autopilot_link --- n_server_link
  n_autopilot_link --- n_platform
  n_cellular --- n_platform
  n_platform --- n_server_link
  n_app --- n_platform
  n_app --- n_server_link
  n_app --- n_cellular
  n_app --- n_autopilot_link
  classDef bus stroke:#58a6ff,stroke-width:2px
  class n_uart_modem,n_uart2_board,n_uart0_console,n_gpio_board bus
  classDef device fill:none,stroke:#888
  class n_sim7600,n_user_led,n_autopilot_board,n_ch9102 device
  classDef pad fill:none,stroke:none
  class p_n_devcert,p_n_bl_uart,p_n_app_main pad
```
