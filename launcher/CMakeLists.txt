# The launcher of a package (launcher.cpp; notes/framework/framework_plan.md, Section 38): soundcardlab(.exe), which starts
# the engine and the gateway and stops them together. It finds a running engine through the engine's own directory
# mapping code (engine/src: engine_dir, shm, platform), which engine_base holds without the engine's processing core
# (framework_plan.md, Section 43.3, item 4).
add_executable(launcher launcher.cpp)
set_target_properties(launcher PROPERTIES OUTPUT_NAME soundcardlab)
target_link_libraries(launcher PRIVATE engine_base)
target_compile_definitions(launcher PRIVATE SCM_VERSION="${SCM_VERSION}")
scm_version_resource(launcher "soundcardlab")  # the version shown in the file's Properties (plan Section 38.12)
# the program's icon on Windows, the drawing alone (packaging/make_icons.py; framework_plan.md, Section 177)
include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/app_icon.cmake")
scm_icon_resource(launcher soundcardlab.ico)
if(WIN32)
    # iphlpapi: the listening sockets and their owners (port_owner.h)
    target_link_libraries(launcher PRIVATE ws2_32 shell32 iphlpapi)
else()
    # dlopen, for the FFT library that the launcher measures FFTW's plans with (launcher.cpp, measure_fft): in libdl
    # with glibc before 2.34, in libc since
    target_link_libraries(launcher PRIVATE ${CMAKE_DL_LIBS})
endif()
