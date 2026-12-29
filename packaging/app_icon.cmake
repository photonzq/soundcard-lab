# A program's icon on Windows (notes/framework/framework_plan.md, Section 177): the icon file of packaging/icons/, which
# packaging/make_icons.py draws from the Android launcher icon, compiled into the program as its first icon resource, so
# that Explorer, shortcuts, Task Manager and a classic console window show it. A resource file of its own, beside the
# version resource (scm_version.cmake, scm_version_resource), so that the two stay apart. Nothing on other systems.
#   scm_icon_resource(<target> <icon file name in packaging/icons>)
include_guard(GLOBAL)

function(scm_icon_resource target icon)
    if(NOT WIN32)
        return()
    endif()
    set(ico "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/icons/${icon}")
    if(NOT EXISTS "${ico}")
        message(FATAL_ERROR "scm_icon_resource: ${ico} is not there (packaging/make_icons.py writes it)")
    endif()
    set(rc "${CMAKE_CURRENT_BINARY_DIR}/${target}_icon.rc")
    # Ordinal 1, the lowest, is the icon Explorer shows for the file. The resource compiler takes forward slashes.
    file(CONFIGURE OUTPUT "${rc}" CONTENT "1 ICON \"${ico}\"\n" @ONLY)
    # the icon file is no source the build scans, so that a new drawing still recompiles the resource
    set_property(SOURCE "${rc}" APPEND PROPERTY OBJECT_DEPENDS "${ico}")
    target_sources(${target} PRIVATE "${rc}")
endfunction()
