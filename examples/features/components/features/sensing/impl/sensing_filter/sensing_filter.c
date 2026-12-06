#include "sensing_filter.h"

int sensing_filter_apply(int raw)
{
    return raw < 0 ? 0 : raw;
}
