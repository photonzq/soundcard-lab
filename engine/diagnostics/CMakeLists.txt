# The engine's check programs and tools: engine/CMakeLists.txt adds this folder excluded from the routine build.
# The checks fill commands and settings as aggregates that name their first fields only, the rest zero by design.
if(NOT MSVC)
    add_compile_options(-Wno-missing-field-initializers)
endif()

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
add_engine_diagnostic(simd_checks engine_core)
# The references of the FIR over blocks (plan Section 71) are the arithmetic as written: no contraction into fused
# multiply-adds by GCC or Clang where the processor has them (MSVC contracts only when asked).
if(NOT MSVC)
    set_source_files_properties(simd_checks.cpp dsp_checks.cpp PROPERTIES COMPILE_OPTIONS "-ffp-contract=off")
endif()
add_engine_diagnostic(fra_periodic_checks engine_core)
add_engine_diagnostic(fra_snr_checks engine_core)
add_engine_diagnostic(spectrum_extras_checks engine_core)
# The correlation page's averager (correlation.h; framework_plan.md, Section 145).
add_engine_diagnostic(correlation_checks engine_core)
# The double-precision FFT behind fft.h, FFTW, oneMKL or pocketfft (framework_plan.md, Sections 73 and 94).
add_engine_diagnostic(fft_checks engine_core)
add_engine_diagnostic(triggered_average_checks engine_core)
add_engine_diagnostic(meters_checks engine_core)
add_engine_diagnostic(pass_checks engine_core)
# The zoom spectrum (zoom.h; framework_plan.md, Section 99.4's checks at 160 dB); --dump DIR writes the chain's stages
# for zoom_reference_check.py.
add_engine_diagnostic(zoom_checks engine_core)
# The modulation on the generator's rows (gen_mod.h; framework_plan.md, Section 105).
add_engine_diagnostic(mod_checks engine_core)
add_engine_diagnostic(filter_feed_tool engine_core)
# The ASIO stream's work at each switch (asio_core.h; framework_plan.md, Section 110.12, step 5), with a simulated
# driver: no SDK and no device needed.
add_engine_diagnostic(asio_core_checks engine_core)
# Floor flicker and phase-noise-like skirts with one tone (framework_plan.md, Section 63).
add_engine_diagnostic(floor_flicker_tool engine_test_source)
add_engine_diagnostic(platform_checks engine_platform)
add_engine_diagnostic(device_rank_check engine_core)  # the rating of interfaces (framework_plan.md, Section 185)
add_engine_diagnostic(layout_dump engine_platform)
# The input's controls (interfaces.md, Section 28.8): the parsers against the Linux test machine's saved data, the
# messages, and on POSIX the running of outside tools.
add_engine_diagnostic(input_controls_checks engine_core)
target_compile_definitions(input_controls_checks PRIVATE SCM_DIAG_DATA="${CMAKE_CURRENT_SOURCE_DIR}/data")
if(NOT WIN32)
    target_sources(input_controls_checks PRIVATE ${PROJECT_SOURCE_DIR}/src/tool_run_posix.cpp)
    target_compile_definitions(input_controls_checks PRIVATE SCM_HAVE_TOOL_RUN=1)
endif()
add_custom_target(diagnostics DEPENDS core_checks command_checks dsp_checks simd_checks fft_checks fra_periodic_checks fra_snr_checks spectrum_extras_checks correlation_checks triggered_average_checks meters_checks pass_checks zoom_checks mod_checks filter_feed_tool asio_core_checks
                  floor_flicker_tool platform_checks layout_dump input_controls_checks device_rank_check)
# The same rating on this computer's own devices: the engine's probe at start, no stream opened (Section 185.14).
if(WIN32)
    add_engine_diagnostic(device_rank_tool engine_win)
    add_dependencies(diagnostics device_rank_tool)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    add_engine_diagnostic(device_rank_tool engine_linux)
    add_dependencies(diagnostics device_rank_tool)
endif()

if(WIN32)
    add_engine_diagnostic(device_lister engine_win)
    add_engine_diagnostic(fft_demo engine_win engine_test_source)
    add_engine_diagnostic(loopback_probe engine_win)
    add_engine_diagnostic(sysfx_tool engine_win)
    add_dependencies(diagnostics device_lister fft_demo loopback_probe sysfx_tool)
    if(ENGINE_WITH_ASIO)
        # The ASIO stream on a real driver (asio_stream.h; framework_plan.md, Section 110.12, step 5): silent outputs
        # unless --noise is given.
        add_engine_diagnostic(asio_stream_check engine_win)
        add_dependencies(diagnostics asio_stream_check)
    endif()
endif()
