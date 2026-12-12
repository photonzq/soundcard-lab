# Removes what identifies the build computer from HDF5's generated src/H5build_settings.c, which HDF5 compiles into
# its library and so into the gateway (notes/framework/framework_plan.md, Section 38.3): the folders of the
# dependencies' sources, builds and installation (in both slash forms, as the install point, the module folder and the
# compiler flags give them) become "<deps>", and the host and user fields are emptied. Run after HDF5 is configured and
# before it is compiled:
#   cmake -DFILE=<build>/src/H5build_settings.c "-DPREFIXES=<deps folder>;<build folder>" -P scrub_build_settings.cmake
file(READ "${FILE}" text)
foreach(prefix IN LISTS PREFIXES)
    if(prefix STREQUAL "")
        continue()
    endif()
    file(TO_CMAKE_PATH "${prefix}" forward)
    string(REPLACE "/" "\\" backward "${forward}")
    string(REPLACE "${forward}" "<deps>" text "${text}")
    string(REPLACE "${backward}" "<deps>" text "${text}")
    # in the C source a backslash is written twice
    string(REPLACE "\\" "\\\\" backward_c "${backward}")
    string(REPLACE "${backward_c}" "<deps>" text "${text}")
endforeach()
# "Configured by" and "Uname information" may hold the user and the host name
string(REGEX REPLACE "(Configured by: )[^\\\\\"]*" "\\1-" text "${text}")
string(REGEX REPLACE "(Uname information: )[^\\\\\"]*" "\\1-" text "${text}")
file(WRITE "${FILE}" "${text}")
message(STATUS "Scrubbed ${FILE}")
