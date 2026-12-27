# PFFFT's double-precision transform as a static library for fft.cpp (SCM_PFFFT; framework_plan.md, Section 159.34):
# the files of third_party/pffft, unchanged, compiled as C without warnings of their own. AArch64 only: there its NEON
# code reads and writes arrays of any alignment (VREQUIRES_ALIGN 0, pf_neon_double.h), which the callers of fft.h rely
# on, while its AVX code elsewhere needs 32-byte arrays. Used by engine/CMakeLists.txt (ENGINE_PFFFT) and
# gateway/CMakeLists.txt (GATEWAY_PFFFT).
function(scm_add_pffft target dir)
    if(NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64|ARM64)$")
        message(FATAL_ERROR "PFFFT serves AArch64 builds only, where its NEON code takes arrays of any alignment; "
                            "this build's processor is ${CMAKE_SYSTEM_PROCESSOR}")
    endif()
    if(NOT TARGET ${target})
        add_library(${target} STATIC "${dir}/src/pffft_double.c" "${dir}/src/pffft_common.c")
        target_include_directories(${target} SYSTEM PUBLIC "${dir}/include/pffft")
        set_target_properties(${target} PROPERTIES C_STANDARD 99 POSITION_INDEPENDENT_CODE ON)
        if(MSVC)
            target_compile_options(${target} PRIVATE /W0)
        else()
            target_compile_options(${target} PRIVATE -w)
        endif()
    endif()
endfunction()
