#include "platform.h"

#include "esp_timer.h"

void platform_init(void)
{
}

uint32_t platform_uptime_ms(void)
{
    return (uint32_t)(esp_timer_get_time() / 1000);
}
