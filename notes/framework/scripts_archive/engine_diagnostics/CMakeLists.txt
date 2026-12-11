# The archive subdirectory is excluded from the routine build in engine/CMakeLists.txt.
function(add_engine_diagnostic name)
    add_executable(${name} ${name}.cpp)
    target_link_libraries(${name} PRIVATE ${ARGN})
    set_target_properties(${name} PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
endfunction()

add_library(engine_test_source STATIC test_source.cpp)
target_link_libraries(engine_test_source PUBLIC engine_core)

add_engine_diagnostic(core_checks engine_test_source)
add_engine_diagnostic(command_checks engine_core)
add_engine_diagnostic(dsp_checks engine_core)
add_engine_diagnostic(meters_checks engine_core)
add_engine_diagnostic(pass_checks engine_core)
add_engine_diagnostic(filter_feed_tool engine_core)
add_engine_diagnostic(platform_checks engine_platform)
add_engine_diagnostic(layout_dump engine_platform)
add_custom_target(diagnostics DEPENDS core_checks command_checks dsp_checks meters_checks pass_checks filter_feed_tool
                  platform_checks layout_dump)

if(WIN32)
    add_engine_diagnostic(device_lister engine_win)
    add_engine_diagnostic(fft_demo engine_win engine_test_source)
    add_engine_diagnostic(loopback_probe engine_win)
    add_engine_diagnostic(sysfx_tool engine_win)
    add_dependencies(diagnostics device_lister fft_demo loopback_probe sysfx_tool)
endif()
