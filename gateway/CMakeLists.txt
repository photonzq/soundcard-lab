cmake_minimum_required(VERSION 3.25)
project(soundcard_gateway LANGUAGES C CXX)

# The compiled gateway between the engine's shared memory and the pages (notes/framework/framework_plan.md, Section 36):
# a port of frontend/gateway.py. It includes the engine's own layout headers (engine/src) and serves frontend/web.

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(ENGINE_SRC "${CMAKE_CURRENT_SOURCE_DIR}/../engine/src")
set(WEB_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../frontend/web")

# CivetWeb (MIT licence): HTTP, files and WebSocket, without TLS, CGI, Lua or server-side includes.
add_library(civetweb STATIC third_party/civetweb/civetweb.c)
target_include_directories(civetweb PUBLIC third_party/civetweb)
target_compile_definitions(civetweb PUBLIC NO_SSL USE_WEBSOCKET NO_CGI NO_CACHING)
if(MSVC)
    target_compile_options(civetweb PRIVATE /W0)
    target_compile_definitions(civetweb PRIVATE _CRT_SECURE_NO_WARNINGS)
else()
    target_compile_options(civetweb PRIVATE -w)
endif()

# yyjson (MIT licence): JSON reading and writing.
add_library(yyjson STATIC third_party/yyjson/yyjson.c)
target_include_directories(yyjson PUBLIC third_party/yyjson)

file(GLOB GATEWAY_SOURCES CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp")
set(ENGINE_SHARED "${ENGINE_SRC}/fft.cpp")
if(WIN32)
    list(APPEND ENGINE_SHARED "${ENGINE_SRC}/shm_win.cpp")
endif()

add_executable(gateway ${GATEWAY_SOURCES} ${ENGINE_SHARED})
target_include_directories(gateway PRIVATE src "${ENGINE_SRC}")
# pocketfft (BSD-3), as the engine vendors it, for the engine's fft.cpp
target_include_directories(gateway SYSTEM PRIVATE "${ENGINE_SRC}/../third_party/pocketfft")
target_link_libraries(gateway PRIVATE civetweb yyjson)
target_compile_definitions(gateway PRIVATE GATEWAY_DEFAULT_WEB="${WEB_DIR}")
if(MSVC)
    target_compile_options(gateway PRIVATE /W4 /permissive- /utf-8 /EHsc /wd4324)
    target_compile_definitions(gateway PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN _CRT_SECURE_NO_WARNINGS)
else()
    target_compile_options(gateway PRIVATE -Wall -Wextra)
endif()
if(WIN32)
    target_link_libraries(gateway PRIVATE ws2_32)
else()
    find_package(Threads REQUIRED)
    target_link_libraries(gateway PRIVATE Threads::Threads ${CMAKE_DL_LIBS})
endif()
