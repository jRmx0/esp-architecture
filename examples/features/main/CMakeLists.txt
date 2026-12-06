# main requires the api components it includes, and the components that implement an api (to link them).
idf_component_register(SRCS "main.c"
                       REQUIRES platform_api sensing_api reporting_api
                                platform_clock sensing_sampler reporting_printer)
