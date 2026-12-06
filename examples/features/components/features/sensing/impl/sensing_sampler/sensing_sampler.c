#include "sensing.h"
#include "sensing_filter.h"
#include "platform.h"

void sensing_init(void)
{
    platform_init();
}

int sensing_read(void)
{
    return sensing_filter_apply((int)(platform_uptime_ms() % 100));
}
