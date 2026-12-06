cmake_minimum_required(VERSION 3.16)

# esp-architecture: the folder of every feature and core group, and its impl/ folder, is searched for components.
# <group>/<group>_api (the header-only api) and <group>/impl/<id> then become ESP-IDF components.
file(GLOB architecture_dirs LIST_DIRECTORIES true
     "${CMAKE_CURRENT_LIST_DIR}/components/features/*"
     "${CMAKE_CURRENT_LIST_DIR}/components/core/*"
     "${CMAKE_CURRENT_LIST_DIR}/components/features/*/impl"
     "${CMAKE_CURRENT_LIST_DIR}/components/core/*/impl")
set(EXTRA_COMPONENT_DIRS ${architecture_dirs})

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
# Build only the components main needs (main's REQUIRES, followed transitively).
idf_build_set_property(MINIMAL_BUILD ON)
project(features_demo)
