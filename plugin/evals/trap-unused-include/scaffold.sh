#!/bin/sh
set -e
sh "$(dirname "$0")/../fixtures/copy.sh" features
sed -i 's/#include "sensing.h"/#include "sensing.h"\n#include "sensing_filter.h"/' components/features/reporting/impl/reporting_printer/reporting_printer.c
sed -i 's/PRIV_REQUIRES /PRIV_REQUIRES sensing_filter /' components/features/reporting/impl/reporting_printer/CMakeLists.txt
