# Interface diagram

Generated from examples/gateway/world.yaml and examples/gateway/manifest by generate_diagrams.py; do not edit. Compare with the hand-drawn draft: compare_diagrams.py.

Each feature and core group with its api headers and its components; an arrow from a user to the header it uses, a dashed arrow from a header to the headers it includes, a thick arrow from the component that implements an api header to it.

```mermaid
flowchart LR
  subgraph e_cellular["cellular (feature)"]
    h_cellular_cell["cellular_cell.h"]
    n_cell["cell"]
  end
  subgraph e_server_link["server link (feature)"]
    h_server_link_mqtt_link["server_link_mqtt_link.h"]
    h_server_link_ota["server_link_ota.h"]
    h_server_link_metrics["server_link_metrics.h"]
    subgraph n_devcert["devcert"]
      h_devcert["devcert.h"]
    end
    n_metrics["metrics"]
    n_monitor["monitor"]
    subgraph n_mqtt_link["mqtt link"]
      h_mqtt_link["mqtt_link.h"]
    end
    n_ota["ota"]
    subgraph n_remote_cmd["remote cmd"]
      h_remote_cmd["remote_cmd.h"]
    end
    subgraph n_usage["usage"]
      h_usage["usage.h"]
    end
  end
  subgraph e_autopilot_link["autopilot link (feature)"]
    h_autopilot_link_ntrip["autopilot_link_ntrip.h"]
    subgraph n_bl_uart["bl uart"]
      h_bl_uart["bl_uart.h"]
    end
    subgraph n_board_link["board link"]
      h_board_link["board_link.h"]
    end
    n_ntrip["ntrip"]
  end
  subgraph e_supervision["supervision (feature)"]
    h_supervision_supervisor["supervision_supervisor.h"]
    subgraph n_gwstate["gwstate"]
      h_gwstate["gwstate.h"]
    end
    n_supervisor["supervisor"]
  end
  subgraph e_platform["platform (core)"]
    h_platform_rmx_codec["platform_rmx_codec.h"]
    h_platform_gw_link["platform_gw_link.h"]
    h_platform_board["platform_board.h"]
    h_platform_settings["platform_settings.h"]
    n_board["board"]
    n_gw_link["gw link"]
    n_gw_tasks["gw tasks"]
    n_rmx_codec["rmx codec"]
    n_settings["settings"]
  end
  n_main["main"]
  n_board_link --> h_bl_uart
  n_board_link --> h_server_link_mqtt_link
  n_board_link --> h_platform_rmx_codec
  n_board_link --> h_platform_gw_link
  n_cell --> h_platform_board
  n_cell --> h_platform_gw_link
  n_devcert --> h_platform_settings
  n_gwstate --> h_platform_settings
  n_main --> h_supervision_supervisor
  n_metrics --> h_mqtt_link
  n_mqtt_link --> h_devcert
  n_mqtt_link --> h_usage
  n_mqtt_link --> h_platform_gw_link
  n_ntrip --> h_board_link
  n_ntrip --> h_platform_settings
  n_ntrip --> h_platform_gw_link
  n_ntrip --> h_platform_rmx_codec
  n_ota --> h_mqtt_link
  n_ota --> h_remote_cmd
  n_ota --> h_platform_rmx_codec
  n_remote_cmd --> h_mqtt_link
  n_remote_cmd --> h_platform_rmx_codec
  n_supervisor --> h_platform_gw_link
  n_supervisor --> h_server_link_mqtt_link
  n_supervisor --> h_cellular_cell
  n_supervisor --> h_server_link_ota
  n_supervisor --> h_gwstate
  n_supervisor --> h_server_link_metrics
  n_supervisor --> h_autopilot_link_ntrip
  n_cell ==>|implements| h_cellular_cell
  n_mqtt_link ==>|implements| h_server_link_mqtt_link
  n_ota ==>|implements| h_server_link_ota
  n_metrics ==>|implements| h_server_link_metrics
  n_ntrip ==>|implements| h_autopilot_link_ntrip
  n_supervisor ==>|implements| h_supervision_supervisor
  n_rmx_codec ==>|implements| h_platform_rmx_codec
  n_gw_link ==>|implements| h_platform_gw_link
  n_board ==>|implements| h_platform_board
  n_settings ==>|implements| h_platform_settings
  classDef entry fill:none,stroke:#888,stroke-dasharray:3 3
  class e_cellular,e_server_link,e_autopilot_link,e_supervision,e_platform entry
  classDef api stroke:#58a6ff,stroke-width:2px
  class h_cellular_cell,h_server_link_mqtt_link,h_server_link_ota,h_server_link_metrics,h_autopilot_link_ntrip,h_supervision_supervisor,h_platform_rmx_codec,h_platform_gw_link,h_platform_board,h_platform_settings api
  classDef main stroke-width:3px
  class n_main main
```
