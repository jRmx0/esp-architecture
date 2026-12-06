#include <stdio.h>

#include "reporting.h"
#include "sensing.h"
#include "platform.h"

void reporting_init(void)
{
    platform_init();
    sensing_init();
}

void reporting_publish(void)
{
    printf("[%u ms] sensing: %d\n", (unsigned)platform_uptime_ms(), sensing_read());
}
