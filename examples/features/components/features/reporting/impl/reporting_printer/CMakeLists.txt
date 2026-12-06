# Requires only the sensing api component, never the component that implements it.
idf_component_register(SRCS "reporting_printer.c" PRIV_REQUIRES reporting_api sensing_api platform_api)
