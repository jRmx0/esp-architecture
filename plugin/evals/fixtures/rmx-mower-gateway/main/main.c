/* app_main: the start order. Modem control first, its pins in the safe state, then the LED and the modem bridge,
 * then the start notice. The task watchdog comes from the configuration. */
#include "esp_err.h"
#include "esp_log.h"
#include "led.h"
#include "modem_bridge.h"
#include "modem_control.h"

static const char *TAG = "main";

void app_main(void)
{
    /* A failed start aborts and restarts the gateway; the pins come back to the safe state and PWRKEY is never pulsed. */
    ESP_ERROR_CHECK(modem_control_init()); /* first: the modem pins in the safe state */
    ESP_ERROR_CHECK(led_init());
    ESP_ERROR_CHECK(modem_bridge_init());
    ESP_ERROR_CHECK(modem_control_send_started());
    ESP_LOGI(TAG, "started");
}
