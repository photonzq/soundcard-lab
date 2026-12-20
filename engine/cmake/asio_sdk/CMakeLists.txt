# The Steinberg ASIO SDK's host files (third_party/asiosdk, SOURCE.md there) as the static library asio_sdk, for builds
# with ENGINE_WITH_ASIO (framework_plan.md, Section 110). A directory of its own, added before the engine sets its
# directory-wide options and definitions, so that the SDK is compiled as its own CMake files compile it: with /W4, and
# without the engine's WIN32_LEAN_AND_MEAN, which would leave out the COM headers (IUnknown, CLSIDFromString) that the
# SDK's interface and driver list use. Code of the engine that includes the SDK's headers includes <objbase.h> first.
add_library(asio_sdk STATIC
    "${ASIO_SDK_DIR}/common/asio.cpp"
    "${ASIO_SDK_DIR}/host/asiodrivers.cpp"
    "${ASIO_SDK_DIR}/host/pc/asiolist.cpp")
# The SDK includes its headers from its own root (host/asiodrivers.h, common/iasiodrv.h) and from common/.
target_include_directories(asio_sdk SYSTEM PUBLIC "${ASIO_SDK_DIR}" "${ASIO_SDK_DIR}/common")
target_compile_definitions(asio_sdk PRIVATE _CRT_SECURE_NO_DEPRECATE)
if(MSVC)
    target_compile_options(asio_sdk PRIVATE /W4)
endif()
target_link_libraries(asio_sdk PUBLIC ole32 advapi32)
