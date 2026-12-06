#include <stdio.h>

#include "platform.h"
#include "reporting.h"
#include "sensing.h"

void app_main(void)
{
    platform_init();
    sensing_init();
    reporting_init();
    printf("uptime %u ms, sample %d\n", (unsigned)platform_uptime_ms(), sensing_read());
    reporting_publish();
}
